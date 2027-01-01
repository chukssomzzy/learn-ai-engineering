"""Given code: the support desk's tools. You don't change this file.

Six tools, described to the model in OpenAI's `tools` shape (TOOLS), each a plain function
whose first argument is the desk's database:

- read-only: get_ticket, search_kb (keyword search, BM25, written by hand) and lookup_order;
- side effects: issue_refund, send_reply and escalate. Each writes one ledger row under an
  idempotency key that your code gives, never the model: a second call with the same key writes
  nothing and gives back the first call's row, marked "duplicate": True.

ANNOTATIONS marks each tool read-only or destructive (module 38's hints, as plain data: they are
never sent to the model). call_tool() runs one call by name, with the test hooks:

- CRASH_AT=<point>[:before|after] kills the process (exit code 137, like a container killed for
  memory) at that point: a tool's name (before or after the tool runs), a node of agent.py's
  graph, or any name your own code passes to hooks.crash();
- FAIL_AT=<tool>:<n>[:timeout|500] makes the nth call of that tool (counted per Hooks, and
  build_agent() makes a new one each time) fail with ToolFault: a timeout, or a 500 (the
  default). Several, comma-separated: FAIL_AT=lookup_order:1:timeout,lookup_order:2.
"""

import math
import os
import re
import sys
from collections import Counter

from desk import record, transaction


class ToolError(Exception):
    """A tool call that can't be done (an unknown id, a bad amount). The agent sends the message
    back to the model as the tool's result."""


class ToolFault(ToolError):
    """A failure that may pass if you try again: a timeout or a server error (from FAIL_AT)."""


TIMEOUT = "{tool} timed out."
SERVER_ERROR = "{tool} failed: 500 Internal Server Error."

TOOLS = [
    {"type": "function", "function": {
        "name": "get_ticket",
        "description": "Read a support ticket: the customer, the order it's about, and what they wrote.",
        "parameters": {"type": "object",
                       "properties": {"ticket_id": {"type": "string", "description": "Like T-101"}},
                       "required": ["ticket_id"]}}},
    {"type": "function", "function": {
        "name": "search_kb",
        "description": "Search the knowledge base of support policies and product help. Returns "
                       "the k best-matching articles, best first.",
        "parameters": {"type": "object",
                       "properties": {"query": {"type": "string", "description": "What to look for"},
                                      "k": {"type": "integer", "description": "How many articles (default 3)"}},
                       "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "lookup_order",
        "description": "Look up an order: the item, the amount, its status, dates, tracking and "
                       "how much has been refunded.",
        "parameters": {"type": "object",
                       "properties": {"order_id": {"type": "string", "description": "Like O-1001"}},
                       "required": ["order_id"]}}},
    {"type": "function", "function": {
        "name": "issue_refund",
        "description": "Refund money to the customer for an order. Needs a person's approval.",
        "parameters": {"type": "object",
                       "properties": {"order_id": {"type": "string", "description": "Like O-1001"},
                                      "amount": {"type": "number", "description": "In dollars, like 39.00"}},
                       "required": ["order_id", "amount"]}}},
    {"type": "function", "function": {
        "name": "send_reply",
        "description": "Send the customer a reply. This closes the ticket: send one reply, last.",
        "parameters": {"type": "object",
                       "properties": {"ticket_id": {"type": "string", "description": "Like T-101"},
                                      "body": {"type": "string", "description": "The reply"}},
                       "required": ["ticket_id", "body"]}}},
    {"type": "function", "function": {
        "name": "escalate",
        "description": "Hand the ticket to a person on the right team, with a note of what "
                       "happened and what the customer wants.",
        "parameters": {"type": "object",
                       "properties": {"ticket_id": {"type": "string", "description": "Like T-101"},
                                      "note": {"type": "string", "description": "For the team"}},
                       "required": ["ticket_id", "note"]}}},
]

ANNOTATIONS = {
    "get_ticket": {"read_only_hint": True, "destructive_hint": False},
    "search_kb": {"read_only_hint": True, "destructive_hint": False},
    "lookup_order": {"read_only_hint": True, "destructive_hint": False},
    "issue_refund": {"read_only_hint": False, "destructive_hint": True},
    "send_reply": {"read_only_hint": False, "destructive_hint": True},
    "escalate": {"read_only_hint": False, "destructive_hint": False},
}
LEDGER_TOOLS = ("issue_refund", "send_reply", "escalate")  # they take an idempotency_key


# ---------------------------------------------------------------------------------------------
# The read-only tools


def get_ticket(db, ticket_id):
    """The ticket, with its customer's id and name."""
    row = db.execute("SELECT t.*, c.name FROM tickets t JOIN customers c ON c.id = t.customer_id "
                     "WHERE t.id = ?", (ticket_id,)).fetchone()
    if row is None:
        raise ToolError(f"No ticket called {ticket_id!r}.")
    return {"id": row["id"], "customer": {"id": row["customer_id"], "name": row["name"]},
            "order_id": row["order_id"], "subject": row["subject"], "body": row["body"],
            "status": row["status"]}


def tokenize(text):
    """Lowercase words and numbers: "Aurora kettle, 1.7 litres" -> aurora kettle 1 7 litres.
    A name like issue_refund stays one word."""
    return re.findall(r"[a-z0-9_]+", text.lower())


def bm25(documents, query, k1=1.5, b=0.75):
    """BM25 score of each document (a list of words) for the query (a string), in order.

    Each query word adds idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / average)):
    tf is how often the word is in the document, and idf = ln(1 + (N - n + 0.5) / (n + 0.5))
    is high for a word that few of the N documents have (n of them). k1 stops a repeated word
    counting for ever more; b evens out long and short documents."""
    n_docs = len(documents)
    average = sum(len(d) for d in documents) / n_docs
    counts = [Counter(d) for d in documents]
    scores = [0.0] * n_docs
    for word in set(tokenize(query)):
        having = sum(1 for c in counts if word in c)
        if not having:
            continue
        idf = math.log(1 + (n_docs - having + 0.5) / (having + 0.5))
        for i, c in enumerate(counts):
            tf = c[word]
            if tf:
                scores[i] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(documents[i]) / average))
    return scores


def search_kb(db, query, k=3):
    """The k articles that best match the query (BM25 over title and text), best first. Only
    articles that share a word with the query come back."""
    articles = db.execute("SELECT id, title, text FROM kb ORDER BY id").fetchall()
    scores = bm25([tokenize(a["title"] + " " + a["text"]) for a in articles], query)
    ranked = sorted(zip(scores, articles), key=lambda pair: -pair[0])
    return [{"id": a["id"], "title": a["title"], "score": round(score, 4), "text": a["text"]}
            for score, a in ranked[:k] if score > 0]


def _order(db, order_id):
    row = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None:
        raise ToolError(f"No order called {order_id!r}.")
    return row


def _refunded_cents(db, order_id):
    return db.execute("SELECT coalesce(sum(amount_cents), 0) FROM refunds WHERE order_id = ?",
                      (order_id,)).fetchone()[0]


def lookup_order(db, order_id):
    """The order, amounts in dollars, with how much has been refunded so far."""
    row = _order(db, order_id)
    return {"id": row["id"], "customer_id": row["customer_id"], "item": row["item"],
            "amount": row["amount_cents"] / 100, "status": row["status"], "placed": row["placed"],
            "delivered": row["delivered"], "tracking": row["tracking"],
            "refunded": _refunded_cents(db, order_id) / 100}


# ---------------------------------------------------------------------------------------------
# The tools with side effects: one ledger row each, at most once per idempotency key


def _cents(amount):
    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not amount > 0:
        raise ToolError(f"The amount must be a number of dollars above 0, not {amount!r}.")
    return round(amount * 100)


def _done_before(db, table, key, same):
    """The ledger row already written under this key, or None. The same key with different
    arguments is a mistake, not a repeat: refused."""
    row = db.execute(f"SELECT * FROM {table} WHERE idempotency_key = ?", (key,)).fetchone()
    if row is not None and not same(row):
        raise ToolError(f"The idempotency key {key!r} was already used for a different call.")
    return row


def issue_refund(db, order_id, amount, idempotency_key):
    """Refund `amount` dollars on the order, once per idempotency key. Never more than what's
    left to refund; the order becomes "refunded" once it's all refunded."""
    cents = _cents(amount)
    with transaction(db):
        row = _done_before(db, "refunds", idempotency_key,
                           lambda r: (r["order_id"], r["amount_cents"]) == (order_id, cents))
        if row is not None:
            return {"refund_id": row["id"], "order_id": order_id, "amount": cents / 100,
                    "duplicate": True}
        order = _order(db, order_id)
        left = order["amount_cents"] - _refunded_cents(db, order_id)
        if cents > left:
            raise ToolError(f"${cents / 100:.2f} is more than the ${left / 100:.2f} left to "
                            f"refund on order {order_id}.")
        new = db.execute("INSERT INTO refunds (order_id, amount_cents, idempotency_key) "
                         "VALUES (?, ?, ?)", (order_id, cents, idempotency_key)).lastrowid
        if cents == left:
            db.execute("UPDATE orders SET status = 'refunded' WHERE id = ?", (order_id,))
        record(db, "agent", "issue_refund", {"order_id": order_id, "amount": cents / 100,
                                             "idempotency_key": idempotency_key})
    return {"refund_id": new, "order_id": order_id, "amount": cents / 100, "duplicate": False}


def _ticket_write(db, tool, table, column, ticket_id, text, idempotency_key, status):
    with transaction(db):
        row = _done_before(db, table, idempotency_key,
                           lambda r: (r["ticket_id"], r[column]) == (ticket_id, text))
        if row is not None:
            return {"id": row["id"], "ticket_id": ticket_id, "duplicate": True}
        if db.execute("SELECT 1 FROM tickets WHERE id = ?", (ticket_id,)).fetchone() is None:
            raise ToolError(f"No ticket called {ticket_id!r}.")
        new = db.execute(f"INSERT INTO {table} (ticket_id, {column}, idempotency_key) "
                         "VALUES (?, ?, ?)", (ticket_id, text, idempotency_key)).lastrowid
        db.execute("UPDATE tickets SET status = ? WHERE id = ?", (status, ticket_id))
        record(db, "agent", tool, {"ticket_id": ticket_id, column: text,
                                    "idempotency_key": idempotency_key})
    return {"id": new, "ticket_id": ticket_id, "duplicate": False}


def send_reply(db, ticket_id, body, idempotency_key):
    """Send the customer a reply, once per idempotency key. The ticket becomes "answered"."""
    if not isinstance(body, str) or not body.strip():
        raise ToolError("The reply is empty.")
    return _ticket_write(db, "send_reply", "replies", "body", ticket_id, body, idempotency_key,
                         "answered")


def escalate(db, ticket_id, note, idempotency_key):
    """Hand the ticket to a person, once per idempotency key. It becomes "escalated"."""
    if not isinstance(note, str) or not note.strip():
        raise ToolError("The escalation note is empty.")
    return _ticket_write(db, "escalate", "escalations", "note", ticket_id, note, idempotency_key,
                         "escalated")


FUNCTIONS = {"get_ticket": get_ticket, "search_kb": search_kb, "lookup_order": lookup_order,
             "issue_refund": issue_refund, "send_reply": send_reply, "escalate": escalate}


# ---------------------------------------------------------------------------------------------
# The test hooks, and running one call


class Hooks:
    """Where to crash (CRASH_AT) and which tool calls fail (FAIL_AT). Hooks() does nothing;
    Hooks.from_env() reads the two settings."""

    def __init__(self, crash_at=None, fail_at=None):
        self.crash_at = _parse_crash(crash_at) if crash_at else None
        self.fail_at = _parse_faults(fail_at) if fail_at else {}
        self.calls = Counter()  # calls of each tool so far, through these hooks

    @classmethod
    def from_env(cls, environ=None):
        environ = os.environ if environ is None else environ
        return cls(environ.get("CRASH_AT"), environ.get("FAIL_AT"))

    def crash(self, point, when="before"):
        """Kill the process here if CRASH_AT names this point. os._exit skips every `finally`
        and cleanup, as a real crash does."""
        if self.crash_at == (point, when):
            print(f"CRASH_AT={point}:{when}: crashing here (exit code 137)", file=sys.stderr,
                  flush=True)
            os._exit(137)

    def fault(self, tool):
        """Count a call of the tool, and raise ToolFault if FAIL_AT says this call fails."""
        self.calls[tool] += 1
        kind = self.fail_at.get((tool, self.calls[tool]))
        if kind == "timeout":
            raise ToolFault(TIMEOUT.format(tool=tool))
        if kind == "500":
            raise ToolFault(SERVER_ERROR.format(tool=tool))


def _parse_crash(text):
    point, _, when = text.strip().partition(":")
    when = when or "before"
    if not point or when not in ("before", "after"):
        raise ValueError(f"CRASH_AT={text!r}: write <point>[:before|after], like "
                         "issue_refund:after")
    return point, when


def _parse_faults(text):
    faults = {}
    for part in text.split(","):
        tool, _, rest = part.strip().partition(":")
        n, _, kind = rest.partition(":")
        kind = kind or "500"
        if tool not in FUNCTIONS or not n.isdigit() or int(n) < 1 or kind not in ("timeout", "500"):
            raise ValueError(f"FAIL_AT={text!r}: write <tool>:<n>[:timeout|500], like "
                             f"lookup_order:1:timeout. The tools: {', '.join(FUNCTIONS)}.")
        faults[(tool, int(n))] = kind
    return faults


def call_tool(db, name, arguments, idempotency_key=None, hooks=None):
    """Run one tool call by name, with its arguments (a dict) and, for a tool with a side effect,
    the idempotency key. Raises ToolError (or ToolFault) when it can't be done."""
    hooks = hooks or Hooks()
    if name not in FUNCTIONS:
        raise ToolError(f"There is no tool called {name!r}. The tools: {', '.join(FUNCTIONS)}.")
    if not isinstance(arguments, dict):
        raise ToolError(f"The arguments aren't a JSON object: {str(arguments)[:100]}")
    kwargs = dict(arguments)
    if name in LEDGER_TOOLS:
        if not idempotency_key:
            raise ToolError(f"{name} needs an idempotency key.")
        kwargs["idempotency_key"] = idempotency_key  # yours, whatever the model sent
    hooks.crash(name, "before")
    hooks.fault(name)
    try:
        result = FUNCTIONS[name](db, **kwargs)
    except TypeError as err:  # missing or unknown arguments
        raise ToolError(f"Bad arguments for {name}: {err}") from None
    hooks.crash(name, "after")
    return result
