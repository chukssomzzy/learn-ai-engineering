"""Reference solution for llm-reliability: harden the course assistant, in 7 tasks (Tasks 1-6
required, 7 optional). Task 6 runs it on a real model: its records are live_run.json and
live_results.json.

The learner's files are the starter's reliable.py with its parts filled in, a .gitignore for
cache.db (Task 2) and, for Task 7, their own test_budget.py. `build(**parts)` swaps a part of
reliable.py for other code, so a module test can plant one mistake and keep everything else right.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLUG = "llm-reliability"
STARTER = (ROOT / f"modules/{SLUG}/starter/reliable.py").read_text()
FILE = f"work/{SLUG}/reliable.py"


def _between(start: str, end: str) -> str:
    begin = STARTER.index(start)
    return STARTER[begin:STARTER.index(end, begin)]


SECTION = "# ---------------------------------------------------------------------------------------------\n"

# What the starter has in place of each part, word for word.
STUBS = {
    "RETRY_STATUSES": "RETRY_STATUSES = None  # replace None with the set of statuses worth trying again\n",
    "retry_after_seconds": _between("def retry_after_seconds(", "def backoff_delay("),
    "backoff_delay": _between("def backoff_delay(", "def chat_with_retries("),
    "chat_with_retries": _between("def chat_with_retries(", SECTION + "# Task 2"),
    "cache_key": _between("def cache_key(", "def cacheable("),
    "cacheable": _between("def cacheable(", "class ResponseCache:"),
    "get": _between("    def get(self, key):", "    def put(self, key, reply):"),
    "put": _between("    def put(self, key, reply):", SECTION + "# Task 3"),
    "lookup": _between("    def lookup(self, vector):", "    def add(self, vector,"),
    "add": _between("    def add(self, vector,", "def pair_scores("),
    "pair_scores": _between("def pair_scores(", "def threshold_table("),
    "threshold_table": _between("def threshold_table(", "THRESHOLD = None"),
    "THRESHOLD": "THRESHOLD = None  # replace None with the threshold tune picks\n",
    "pick_threshold": _between("def pick_threshold(", SECTION + "# Task 4"),
    "chat_with_fallback": _between("def chat_with_fallback(", SECTION + "# Task 5"),
    "stream_chat": _between("def stream_chat(", SECTION + "# Task 7"),
    "percentile_95": _between("def percentile_95(", "def cost_of("),
    "cost_of": _between("def cost_of(", SECTION + "# Given"),
}

RETRY_STATUSES = "RETRY_STATUSES = {408, 429, 500, 502, 503, 504}\n"

RETRY_AFTER_SECONDS = '''def retry_after_seconds(value, now=None):
    if not value:
        return None
    try:
        seconds = float(value)
    except ValueError:
        try:
            when = email.utils.parsedate_to_datetime(value)
        except (TypeError, ValueError, IndexError):
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        seconds = (when - (now or datetime.now(timezone.utc))).total_seconds()
    return max(0.0, seconds)


'''

BACKOFF_DELAY = '''def backoff_delay(attempt, rng=random):
    return rng.uniform(0, min(MAX_DELAY, BASE_DELAY * 2 ** attempt))


'''

CHAT_WITH_RETRIES = '''def chat_with_retries(client, model, messages, attempts=MAX_ATTEMPTS, sleep=time.sleep,
                      rng=random, **params):
    body = {"model": model, "messages": messages, **params}
    for attempt in range(attempts):
        try:
            response = client.post("/chat/completions", json=body)
        except httpx.TransportError as err:  # a timeout, a refused or a broken connection
            problem = AssistantError(None, f"no answer from the model API ({type(err).__name__})")
            wait = None
        else:
            if not response.is_error:
                return response.json()
            problem = AssistantError(response.status_code, assistant._error_message(response))
            if response.status_code not in RETRY_STATUSES:
                raise problem  # 400, 401, 403, 404, 422...: trying again won't help
            wait = retry_after_seconds(response.headers.get("retry-after"))
        if attempt == attempts - 1:
            raise problem
        if wait is None:
            wait = backoff_delay(attempt, rng)
        elif wait > MAX_RETRY_AFTER:
            raise problem
        say(f"({problem.status or 'no answer'}: trying again in {wait:.1f} s)")
        sleep(wait)


'''

CACHE_KEY = '''def cache_key(model, messages, params=None):
    text = json.dumps([CACHE_VERSION, model, messages, params or {}], sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


'''

CACHEABLE = '''def cacheable(reply):
    choice = reply["choices"][0]
    return choice.get("finish_reason") == "stop" and bool(choice["message"].get("content"))


'''

GET = '''    def get(self, key):
        row = self.db.execute("SELECT reply, saved FROM responses WHERE key = ?",
                              (key,)).fetchone()
        if row is None or self.clock() - row[1] >= self.ttl:
            self.misses += 1
            return None
        self.hits += 1
        return json.loads(row[0])

'''

PUT = '''    def put(self, key, reply):
        self.db.execute("INSERT OR REPLACE INTO responses VALUES (?, ?, ?)",
                        (key, json.dumps(reply), self.clock()))
        self.db.commit()


'''

LOOKUP = '''    def lookup(self, vector):
        query = normalise(vector)
        best, best_score = None, -1.0
        for entry in self.entries:
            score = sum(a * b for a, b in zip(query, entry["vector"]))
            if score > best_score:
                best, best_score = entry, score
        if best is None or best_score < self.threshold:
            self.misses += 1
            return None
        self.hits += 1
        return best_score, best

'''

ADD = '''    def add(self, vector, question, result):
        self.entries.append({"vector": normalise(vector), "question": question, "result": result})


'''

PAIR_SCORES = '''def pair_scores(client, settings, pairs):
    texts = [p["a"] for p in pairs] + [p["b"] for p in pairs]
    vectors = [normalise(v) for v in embed(client, settings["embed_model"], texts,
                                           settings["embed_dimensions"])]
    n = len(pairs)
    return [sum(x * y for x, y in zip(vectors[i], vectors[n + i])) for i in range(n)]


'''

THRESHOLD_TABLE = '''def threshold_table(scores, labels, thresholds=THRESHOLDS):
    same = [s for s, label in zip(scores, labels) if label]
    different = [s for s, label in zip(scores, labels) if not label]
    rows = []
    for t in thresholds:
        hit_rate = sum(s >= t for s in same) / len(same) if same else 0.0
        rows.append({"threshold": t, "hit_rate": hit_rate,
                     "wrong_hits": sum(s >= t for s in different)})
    return rows


'''

THRESHOLD = "THRESHOLD = 0.94\n"

PICK_THRESHOLD = '''def pick_threshold(rows):
    for row in sorted(rows, key=lambda row: row["threshold"]):
        if row["wrong_hits"] == 0:
            return row["threshold"]
    return None


'''

CHAT_WITH_FALLBACK = '''def chat_with_fallback(client, model, fallback, messages, **options):
    try:
        return chat_with_retries(client, model, messages, **options), model
    except AssistantError as err:
        if not fallback or (err.status is not None and err.status not in RETRY_STATUSES):
            raise
        say(f"({model} failed with {err.status or 'no answer'}: asking {fallback} instead)")
        return chat_with_retries(client, fallback, messages, **options), fallback


'''

STREAM_CHAT = '''def stream_chat(client, model, messages, on_text=None, clock=time.perf_counter):
    body = {"model": model, "messages": messages, "stream": True,
            "stream_options": {"include_usage": True}}
    started = clock()
    first, pieces, usage, done = None, [], None, False
    try:
        with client.stream("POST", "/chat/completions", json=body) as response:
            if response.is_error:
                response.read()
                raise AssistantError(response.status_code, assistant._error_message(response))
            for line in response.iter_lines():
                if not line.startswith("data:"):
                    continue  # blank lines between events, and comments
                data = line[len("data:"):].strip()
                if data == "[DONE]":
                    done = True
                    break
                chunk = json.loads(data)
                if chunk.get("usage"):
                    usage = chunk["usage"]
                for choice in chunk.get("choices") or []:
                    piece = (choice.get("delta") or {}).get("content")
                    if piece:
                        if first is None:
                            first = clock() - started
                        pieces.append(piece)
                        if on_text is not None:
                            on_text(piece)
    except httpx.TransportError as err:  # no answer, or the connection dropped halfway
        raise AssistantError(None, f"the stream broke off ({type(err).__name__}): the answer may be cut off") from err
    if not done:
        raise AssistantError(None, "the stream stopped before data: [DONE]: the answer may be cut off")
    return {"text": "".join(pieces), "ttft": first, "seconds": clock() - started, "usage": usage}


'''

PERCENTILE_95 = '''def percentile_95(values):
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


'''

COST_OF = '''def cost_of(usage, prices=PRICES):
    if not usage:
        return 0.0
    return (usage["prompt_tokens"] * prices["input"]
            + usage["completion_tokens"] * prices["output"]) / 1_000_000


'''

PARTS = {"RETRY_STATUSES": RETRY_STATUSES, "retry_after_seconds": RETRY_AFTER_SECONDS,
         "backoff_delay": BACKOFF_DELAY, "chat_with_retries": CHAT_WITH_RETRIES,
         "cache_key": CACHE_KEY, "cacheable": CACHEABLE, "get": GET, "put": PUT,
         "lookup": LOOKUP, "add": ADD, "pair_scores": PAIR_SCORES,
         "threshold_table": THRESHOLD_TABLE, "THRESHOLD": THRESHOLD,
         "pick_threshold": PICK_THRESHOLD, "chat_with_fallback": CHAT_WITH_FALLBACK,
         "stream_chat": STREAM_CHAT, "percentile_95": PERCENTILE_95, "cost_of": COST_OF}

# The file as it stands at the end of each task (the lesson builds it up in this order).
TASK1 = {k: PARTS[k] for k in ("RETRY_STATUSES", "retry_after_seconds", "backoff_delay",
                               "chat_with_retries")}
TASK2 = {**TASK1, **{k: PARTS[k] for k in ("cache_key", "cacheable", "get", "put")}}
TASK3 = {**TASK2, **{k: PARTS[k] for k in ("lookup", "add", "pair_scores", "threshold_table",
                                           "THRESHOLD", "pick_threshold")}}
TASK4 = {**TASK3, "chat_with_fallback": CHAT_WITH_FALLBACK}
TASK5 = {**TASK4, "stream_chat": STREAM_CHAT}
REQUIRED = TASK5


def build(**parts: str) -> str:
    """reliable.py with these parts filled in (and every other part as the starter has it)."""
    code = STARTER
    for name, text in parts.items():
        assert code.count(STUBS[name]) == 1, name
        code = code.replace(STUBS[name], text)
    return code


SOLUTION = build(**PARTS)

GITIGNORE = """# The exact cache (Task 2): answers kept on this computer, never committed.
cache.db
"""

# Task 7 (optional): the learner's own budget test, as the lesson gives it.
BUDGET_TEST = '''"""Latency and cost budgets for the assistant, on the fake model."""

import time

import pytest

from assistant import build_index, load_settings
from reliable import ask, cost_of, open_client, percentile_95

QUESTIONS = ["How do I undo my last commit?", "What does a KeyError mean?",
             "How do I run one test file with pytest?"]
P95_SECONDS = 1.0  # the slowest answer, nearly: 95 in 100 must be faster than this
DOLLARS_PER_QUESTION = 0.001  # at PRICES, the paid price


@pytest.fixture(scope="module")
def runs():
    """Ask each question twice, with no cache (the slow, costly path), timing each answer."""
    settings = load_settings()
    with open_client(settings) as client:
        index = build_index(client, settings)
        found = []
        for question in QUESTIONS * 2:
            started = time.perf_counter()
            result = ask(client, index, settings, question)
            found.append((time.perf_counter() - started, result))
    return found


def test_p95_latency_is_under_budget(runs):
    p95 = percentile_95([seconds for seconds, _ in runs])
    assert p95 < P95_SECONDS, f"p95 latency {p95:.2f} s is over the budget of {P95_SECONDS} s"


def test_cost_per_question_is_under_budget(runs):
    for _, result in runs:
        assert result["model"] is not None, f"{result['question']!r} never reached the model"
    dollars = sum(cost_of(result["usage"]) for _, result in runs) / len(runs)
    assert dollars < DOLLARS_PER_QUESTION, f"${dollars:.5f} a question is over the budget"
'''


def write(learner: Path, gitignore: str | None = GITIGNORE, **parts: str) -> None:
    """reliable.py with every part, then these parts swapped in, and the .gitignore."""
    write_only(learner, gitignore=gitignore, **{**PARTS, **parts})


def write_only(learner: Path, gitignore: str | None = GITIGNORE, **parts: str) -> None:
    """reliable.py with only these parts filled in."""
    (learner / FILE).write_text(build(**parts))
    if gitignore is not None:
        (learner / "work" / SLUG / ".gitignore").write_text(gitignore)


# ---------------------------------------------------------------------------------------------
# Task 6: the records `uv run course live llm-reliability` leaves, built here (never run)

LIVE = f"work/{SLUG}/live_run.json"
RESULTS = f"work/{SLUG}/live_results.json"
LIVE_MODEL = "gemini-3.5-flash-lite"


def embed_call(n: int = 1, size: int = 3072, status: int = 200) -> dict:
    return {"path": "/v1beta/openai/embeddings", "status": status, "model": None,
            "response_id": None, "finish_reason": None, "usage": None,
            "reply_preview": f"{n} vector{'s' if n != 1 else ''} of {size} numbers"
            if status == 200 else "error: Resource has been exhausted",
            "seconds": 0.3, "message_count": None}


def chat_call(status: int = 200, seconds: float = 1.2, model: str = LIVE_MODEL) -> dict:
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "abc123", "finish_reason": "stop" if status == 200 else None,
            "usage": {"prompt_tokens": 1250, "completion_tokens": 70, "total_tokens": 1320},
            "reply_preview": "Run `git reset --soft HEAD~1` [git-undo#8]." if status == 200
            else "error: Resource has been exhausted", "seconds": seconds, "message_count": 2}


def live_calls(index: bool = True) -> list[dict]:
    """A first live run: the index (3 requests), pass 1 (4 questions), the stream, pass 2."""
    calls = [embed_call(100), embed_call(100), embed_call(56)] if index else []
    for _ in range(4):
        calls += [embed_call(), chat_call()]
    calls += [embed_call(), chat_call(seconds=2.1)]
    calls += [embed_call() for _ in range(4)]
    return calls


def live_results(**changes) -> dict:
    data = {"model": LIVE_MODEL,
            "questions": ["How do I undo my last commit?", "What does a KeyError mean?",
                          "How do I run one test file with pytest?", "What does git status show?"],
            "first_pass": {"model_calls": 4, "cache_hits": 0, "top_scores": [0.78, 0.74, 0.76, 0.75]},
            "second_pass": {"model_calls": 0, "cache_hits": 4, "top_scores": [0.78, 0.74, 0.76, 0.75]},
            "stream": {"ttft": 0.61, "seconds": 2.15, "characters": 310,
                       "usage": {"prompt_tokens": 1250, "completion_tokens": 70, "total_tokens": 1320}}}
    data.update(changes)
    return data


def write_live_run(learner: Path, calls: list | None = None, results: dict | None = None,
                   commit: bool = True, **top) -> None:
    record = {"slug": SLUG, "when": "2026-12-20T10:00:00Z",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": live_calls() if calls is None else calls, **top}
    (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    if results is not False:
        (learner / RESULTS).write_text(json.dumps(results or live_results(), indent=2) + "\n")
    if commit:
        subprocess.run(["git", "add", "-A", f"work/{SLUG}"], cwd=learner, check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                        "commit", "-q", "-m", "Live run"], cwd=learner, check=True)


def write_budget_test(learner: Path, text: str = BUDGET_TEST) -> None:
    (learner / "work" / SLUG / "test_budget.py").write_text(text)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    write_budget_test(learner)
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-6, as the lesson leaves them: Task 7 isn't done."""
    write_only(learner, **REQUIRED)
    write_live_run(learner)
