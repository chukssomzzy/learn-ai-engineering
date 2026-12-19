"""Reference solution for llm-retrieval-tuning: make the Q&A bot find the right chunks, in 7 tasks
(Tasks 1-6 required, 7 optional). Task 6 runs on a real model: its record is live_run.json.

The learner's tune.py is the starter with each function written. `build(**parts)` swaps a
function for other code (a part is named after its function), so a module test can plant one
mistake and keep everything else right. results.json is what `tune.py` (and `--held-out`) write
when they run; `results()` makes the same log from recorded ranks, so a test needn't embed.
"""

import json
import math
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "modules/llm-retrieval-tuning"
STARTER = (MODULE / "starter/tune.py").read_text()
FILE = "work/llm-retrieval-tuning/tune.py"
RESULTS = "work/llm-retrieval-tuning/results.json"

# Each function's stub in the starter: its def line, docstring and `raise NotImplementedError`.
STUBS = {m.group(1): m.group(0) for m in re.finditer(
    r"^def (\w+)\(.*?\n    raise NotImplementedError\n", STARTER, re.MULTILINE | re.DOTALL)}

WHY = "best recall@5 and MRR on the dev set, though nothing beat the noise"  # final_choice()'s

CODE = {
    "vector_search": '''def vector_search(index, question, k):
    """Task 1: the k closest chunks, best first, without their scores."""
    return [chunk for score, chunk in search(index, question, k)]
''',
    "measure": '''def measure(index, cases, search_fn=vector_search, k=SEARCH_K):
    """Task 1: recall@1, @3, @5, MRR and the ranks, for search_fn on the cases."""
    ranks = {}
    for case in cases:
        chunks = search_fn(index, case["question"], k)
        ranks[case["id"]] = first_relevant_rank(chunks, case)
    return {"recall@1": recall_at_k(ranks, 1), "recall@3": recall_at_k(ranks, 3),
            "recall@5": recall_at_k(ranks, 5), "mrr": mean_reciprocal_rank(ranks), "ranks": ranks}
''',
    "chunk_words": '''def chunk_words(lesson, size, overlap):
    """Task 2: chunks of `size` words, each starting `overlap` words before the last one ends."""
    words = lesson["text"].split()
    texts = []
    start = 0
    while True:
        texts.append(" ".join(words[start:start + size]))
        if start + size >= len(words):
            break
        start = start + size - overlap
    return make_chunks(lesson, texts)
''',
    "verdict": '''def verdict(before, after, k=5):
    """Task 2: "beats the noise", "worse" or "no real change", from the flips at recall@k."""
    fixed, broken = flips(found(before, k), found(after, k))
    if coin_chance(len(fixed), len(broken)) < 0.05:
        if len(fixed) > len(broken):
            return "beats the noise"
        return "worse"
    return "no real change"
''',
    "split_sections": '''def split_sections(lesson):
    """Task 3: (heading, text) pairs, cut at the Markdown headings outside code blocks."""
    sections = []
    heading = lesson["title"]
    lines = []
    in_code = False
    for text_line in lesson["text"].splitlines():
        if text_line.lstrip().startswith("```"):
            in_code = not in_code
        if not in_code and re.match(r"#{1,6} ", text_line):
            if "\\n".join(lines).strip():
                sections.append((heading, "\\n".join(lines).strip()))
            heading = text_line.lstrip("#").strip()
            lines = []
        lines.append(text_line)
    if "\\n".join(lines).strip():
        sections.append((heading, "\\n".join(lines).strip()))
    return sections
''',
    "chunk_sections": '''def chunk_sections(lesson, max_chars=SECTION_CHARS, header=False):
    """Task 3: a chunk per section, long ones cut at sentences; optional headers."""
    headings = []
    texts = []
    for heading, text in split_sections(lesson):
        if len(text) <= max_chars:
            pieces = [text]
        else:
            pieces = pack(split_sentences(text), max_chars, " ")
        for piece in pieces:
            headings.append(heading)
            texts.append(piece)
    chunks = make_chunks(lesson, texts)
    if header:
        for chunk, heading in zip(chunks, headings):
            chunk["header"] = lesson["title"] + SEPARATOR + heading
    return chunks
''',
    "bm25_index": '''def bm25_index(chunks):
    """Task 4: the word counts BM25 needs, counted once."""
    counts = [Counter(tokenize(search_text(chunk))) for chunk in chunks]
    lengths = [sum(count.values()) for count in counts]
    df = Counter()
    for count in counts:
        df.update(count.keys())
    return {"counts": counts, "lengths": lengths, "average": sum(lengths) / len(lengths),
            "df": df, "n": len(chunks)}
''',
    "bm25_scores": '''def bm25_scores(bm25, query, k1=K1, b=B):
    """Task 4: every chunk's BM25 score for the query, in chunk order."""
    terms = set(tokenize(query))
    scores = []
    for count, length in zip(bm25["counts"], bm25["lengths"]):
        score = 0
        for term in terms:
            tf = count[term]
            if tf == 0:
                continue
            df = bm25["df"][term]
            idf = math.log(1 + (bm25["n"] - df + 0.5) / (df + 0.5))
            score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / bm25["average"]))
        scores.append(score)
    return scores
''',
    "bm25_search": '''def bm25_search(index, question, k):
    """Task 4: the k chunks with the best BM25 scores, leaving out 0."""
    scores = bm25_scores(index["bm25"], question)
    order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    return [index["chunks"][i] for i in order if scores[i] > 0][:k]
''',
    "rrf": '''def rrf(rankings, k=RRF_K):
    """Task 4: every id, sorted by its fused score, best first."""
    fused = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            fused[chunk_id] = fused.get(chunk_id, 0) + 1 / (k + rank)
    return sorted(fused, key=lambda chunk_id: fused[chunk_id], reverse=True)
''',
    "hybrid_search": '''def hybrid_search(index, question, k):
    """Task 4: vector and BM25 results, fused: the top k chunks."""
    vector_ids = [chunk["id"] for chunk in vector_search(index, question, DEPTH)]
    bm25_ids = [chunk["id"] for chunk in bm25_search(index, question, DEPTH)]
    by_id = {chunk["id"]: chunk for chunk in index["chunks"]}
    return [by_id[chunk_id] for chunk_id in rrf([vector_ids, bm25_ids])[:k]]
''',
    "rerank_search": '''def rerank_search(index, question, k, first_stage=vector_search):
    """Task 5: CANDIDATES chunks from the first stage, reordered by the reranker: the k best."""
    candidates = first_stage(index, question, CANDIDATES)
    scores = load_reranker().predict([(question, search_text(chunk)) for chunk in candidates])
    order = sorted(range(len(candidates)), key=lambda i: scores[i], reverse=True)
    return [candidates[i] for i in order[:k]]
''',
    "final_choice": f'''def final_choice():
    """Task 5: the final pipeline, and why."""
    return "rerank", "{WHY}"
''',
    "rewrite_query": '''def rewrite_query(question):
    """Task 6: the model's search query for the question."""
    messages = [{"role": "system", "content": REWRITE}, {"role": "user", "content": question}]
    reply = chat(messages)
    for reply_line in reply.splitlines():
        query = reply_line.strip().strip('"').strip()
        if query:
            return query
    return question
''',
    "rewritten_cases": '''def rewritten_cases(cases):
    """Task 6: a copy of each case, with its question rewritten."""
    rewritten = []
    for case in cases:
        new = dict(case)
        new["question"] = rewrite_query(case["question"])
        rewritten.append(new)
    return rewritten
''',
    "second_model_result": '''def second_model_result(chunks, cases):
    """Task 7 (optional): the final pipeline, with the chunks embedded by SECOND_MODEL."""
    index = build_index(chunks, model=SECOND_MODEL)
    return measure(index, cases, rerank_search)
''',
}

TASKS = {1: ["vector_search", "measure"], 2: ["chunk_words", "verdict"],
         3: ["split_sections", "chunk_sections"],
         4: ["bm25_index", "bm25_scores", "bm25_search", "rrf", "hybrid_search"],
         5: ["rerank_search", "final_choice"], 6: ["rewrite_query", "rewritten_cases"],
         7: ["second_model_result"]}
REQUIRED = [name for task, names in TASKS.items() if task != 7 for name in names]


def build(**parts: str) -> str:
    """The learner's tune.py: the starter, with these functions written (stubs for the rest)."""
    unknown = set(parts) - set(STUBS)
    assert not unknown, unknown
    text = STARTER
    for name, code in parts.items():
        assert STUBS[name] in text, name
        text = text.replace(STUBS[name], code, 1)
    return text


SOLUTION = build(**CODE)


def upto(task: int) -> dict:
    """The functions written by the end of this task (required ones only)."""
    return {name: CODE[name] for n, names in TASKS.items() if n <= task and n != 7
            for name in names}


# ---------------------------------------------------------------------------------------------
# results.json, as tune.py writes it. The ranks are the reference's on the dev and held-out sets
# (recorded on an Apple-silicon Mac; checks recompute what they compare, so a few ranks moving on
# another computer can't fail them).

N = None
DEV_RANKS = {  # name: (ranks, chunks)
    "baseline": ({"q20": 1, "q15": N, "q11": 5, "q27": 1, "q07": N, "q06": 2, "q12": 3, "q16": 3,
                  "q10": 1, "q26": 2, "q30": 1, "q22": 2, "q17": 4}, 256),
    "words 100/0": ({"q20": N, "q15": N, "q11": 1, "q27": 1, "q07": 10, "q06": N, "q12": 1,
                     "q16": 1, "q10": 7, "q26": N, "q30": 2, "q22": 1, "q17": N}, 284),
    "words 100/25": ({"q20": 1, "q15": N, "q11": 1, "q27": 1, "q07": N, "q06": N, "q12": 2,
                      "q16": 3, "q10": N, "q26": N, "q30": 2, "q22": 5, "q17": 2}, 373),
    "words 200/50": ({"q20": 2, "q15": 9, "q11": 1, "q27": 2, "q07": 2, "q06": 3, "q12": 4,
                      "q16": 1, "q10": N, "q26": N, "q30": N, "q22": 2, "q17": 2}, 188),
    "sections": ({"q20": 1, "q15": 1, "q11": 3, "q27": 1, "q07": 6, "q06": N, "q12": 1, "q16": N,
                  "q10": 3, "q26": 10, "q30": 1, "q22": 2, "q17": 1}, 300),
    "sections + header": ({"q20": 1, "q15": 2, "q11": 1, "q27": 1, "q07": 6, "q06": N, "q12": 1,
                           "q16": N, "q10": 1, "q26": 8, "q30": 1, "q22": 2, "q17": 1}, 300),
    "BM25": ({"q20": N, "q15": 1, "q11": 1, "q27": 1, "q07": 9, "q06": 6, "q12": 3, "q16": N,
              "q10": 1, "q26": N, "q30": 1, "q22": N, "q17": 1}, 300),
    "hybrid": ({"q20": 7, "q15": 1, "q11": 1, "q27": 1, "q07": 7, "q06": 10, "q12": 1, "q16": N,
                "q10": 1, "q26": N, "q30": 1, "q22": 4, "q17": 1}, 300),
    "rerank": ({"q20": 3, "q15": 1, "q11": 1, "q27": 1, "q07": 5, "q06": N, "q12": 1, "q16": 3,
                "q10": 1, "q26": 4, "q30": 1, "q22": 2, "q17": 1}, 300),
}
SECOND_RANKS = {"q20": 4, "q15": 1, "q11": 1, "q27": 1, "q07": 5, "q06": N, "q12": 1, "q16": 2,
                "q10": 1, "q26": 4, "q30": 1, "q22": 2, "q17": 1}
HELD_OUT_RANKS = {
    "baseline": {"q28": 1, "q02": 3, "q14": N, "q19": N, "q03": 4, "q18": 7, "q25": 2, "q08": N,
                 "q09": N, "q24": 2, "q01": 3, "q04": 2, "q21": 1},
    "final": {"q28": 2, "q02": 1, "q14": 1, "q19": 4, "q03": 2, "q18": 3, "q25": 1, "q08": N,
              "q09": 1, "q24": 3, "q01": 1, "q04": 6, "q21": 1},
}
EXPERIMENTS = {2: ["words 100/0", "words 100/25", "words 200/50"],
               3: ["sections", "sections + header"], 4: ["BM25", "hybrid"], 5: ["rerank"]}


def found(ranks, k=5):
    return {i: r is not None and r <= k for i, r in ranks.items()}


def ref_verdict(before, after, k=5):
    b, a = found(before, k), found(after, k)
    fixed = sorted(i for i in b if not b[i] and a[i])
    broken = sorted(i for i in b if b[i] and not a[i])
    n = len(fixed) + len(broken)
    chance = 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(
        max(len(fixed), len(broken)), n + 1)) / 2 ** n)
    if chance < 0.05:
        return fixed, broken, "beats the noise" if len(fixed) > len(broken) else "worse"
    return fixed, broken, "no real change"


def entry(ranks, before=None, chunks=None) -> dict:
    """One result, as measure() and tune.py's experiment() make it."""
    n = len(ranks)
    result = {f"recall@{k}": sum(1 for r in ranks.values() if r is not None and r <= k) / n
              for k in (1, 3, 5)}
    result["mrr"] = sum(1 / r for r in ranks.values() if r is not None) / n
    result["ranks"] = dict(ranks)
    if before is not None:
        result["fixed"], result["broken"], result["verdict"] = ref_verdict(before, ranks)
    if chunks is not None:
        result["chunks"] = chunks
    return result


def results(task: int = 7) -> dict:
    """results.json as tune.py leaves it after this task (5 and on: with the held-out set)."""
    base = DEV_RANKS["baseline"][0]
    dev = {"baseline": entry(base, chunks=256)}
    for n, names in EXPERIMENTS.items():
        if n <= task:
            for name in names:
                ranks, chunks = DEV_RANKS[name]
                dev[name] = entry(ranks, base, chunks)
    log = {"dev": dev}
    if task >= 7:
        dev["second model"] = entry(SECOND_RANKS, DEV_RANKS["rerank"][0])
    if task >= 5:
        log["held_out"] = {"pipeline": "rerank", "why": WHY,
                           "baseline": entry(HELD_OUT_RANKS["baseline"]),
                           "final": entry(HELD_OUT_RANKS["final"], HELD_OUT_RANKS["baseline"])}
    return log


def write_results(learner: Path, log: dict) -> None:
    (learner / RESULTS).write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")


def write(learner: Path, log: dict | None = None, **parts: str) -> None:
    """Write tune.py (the full solution, with some functions replaced) and results.json (the
    whole log, unless another is given)."""
    (learner / FILE).write_text(build(**{**CODE, **parts}))
    write_results(learner, results() if log is None else log)


def write_only(learner: Path, log: dict | None = None, **parts: str) -> None:
    """Write tune.py with only these functions written, and results.json if given."""
    (learner / FILE).write_text(build(**parts))
    if log is not None:
        write_results(learner, log)


# ---------------------------------------------------------------------------------------------
# The live run's record

LIVE = "work/llm-retrieval-tuning/live_run.json"
DEV_SIZE = 13  # one rewrite per dev question with a lesson


def live_call(preview: str, *, status: int = 200, model: str = "gemini-3.5-flash-lite",
              message_count: int = 2) -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": "stop" if status == 200 else None,
            "usage": {"prompt_tokens": 90, "completion_tokens": 9, "total_tokens": 99},
            "reply_preview": preview, "seconds": 0.6, "message_count": message_count}


LIVE_CALLS = [live_call(f"git command search query {n}") for n in range(DEV_SIZE)]


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True, **top) -> None:
    """Write work/llm-retrieval-tuning/live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-retrieval-tuning", "when": "2026-12-18T10:00:00+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": LIVE_CALLS if calls is None else calls, **top}
    (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        subprocess.run([*git, "add", LIVE], cwd=learner, check=True)
        subprocess.run([*git, "commit", "-q", "-m", "Live run"], cwd=learner, check=True)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-6: Task 7 isn't done."""
    write_only(learner, results(6), **upto(6))
    write_live_run(learner)
