"""Shared helpers for this module's task checks (not a test file itself).

The learner tunes the course Q&A bot's search in work/llm-retrieval-tuning/tune.py, with two
given files beside it: index.py (chunk, embed, search) and evals.py (the test set and metrics).
The checks load all three as the learner's own code does. Embeddings go through index.embed(),
which is course.embeddings.embed_cached(): vectors are kept on disk, so only the baseline's 256
chunks (and the questions) are ever embedded here, and only the first time. The checks never
embed the other chunkings: chunkers are compared text for text with the reference, and their
measured results are read from results.json and checked for consistency.

Anything that talks to a model talks to the course's fake model server (this module's
fake_llm.json), on a free port. No real model is ever called.

Rankings come from real models and can differ in the last digits between computers, so the
checks compare the learner's result with the reference computed here, in the same run, never
with numbers written down in advance.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import math
import os
import re
import sys
from collections import Counter

from course.testing import FriendlyFailure, fail, fake_llm, load_solution, work_dir

FILE = "tune.py"
KEY = "course-test-key"
MODEL = "course-model"

# Lesson anchors
DEV_SET = "lesson.md#tuning-needs-a-dev-set"
NOISE = "lesson.md#a-real-gain-or-noise"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
SEARCH = "lesson.md#the-search-youre-tuning"
SIZES = "lesson.md#chunk-size-and-overlap"
STRUCTURE = "lesson.md#structure-aware-chunks"
HEADINGS = "lesson.md#headings-not-code-comments"
HEADERS = "lesson.md#contextual-headers"
BM25 = "lesson.md#keyword-search-bm25"
BM25_EXAMPLE = "lesson.md#bm25-on-three-documents"
RRF = "lesson.md#hybrid-search-reciprocal-rank-fusion"
RERANK = "lesson.md#reranking-with-a-cross-encoder"
HELD_OUT = "lesson.md#the-held-out-set-once"
REWRITING = "lesson.md#query-rewriting"
MODELS = "lesson.md#choosing-an-embedding-model"
REAL = "lesson.md#real-models"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-a-baseline"
TASK2 = "lesson.md#task-2-chunk-size-and-overlap"
TASK3 = "lesson.md#task-3-structure-aware-chunks"
TASK4 = "lesson.md#task-4-hybrid-search"
TASK5 = "lesson.md#task-5-rerank"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
TASK7 = "lesson.md#task-7-try-a-second-embedding-model"

# The starter's settings: the lesson's numbers (and the checks) depend on them.
SETTINGS = {"SEARCH_K": 10, "WORD_SETTINGS": [(100, 0), (100, 25), (200, 50)], "SECTION_CHARS": 800,
            "SEPARATOR": " › ", "K1": 1.5, "B": 0.75, "RRF_K": 60, "DEPTH": 50, "CANDIDATES": 20,
            "SECOND_MODEL": "sentence-transformers/all-MiniLM-L6-v2"}
GIVEN = ("search", "build_index", "chunk_all", "chunk_lesson", "make_chunks", "pack", "search_text",
         "split_sentences", "first_relevant_rank", "flips", "coin_chance", "found", "tokenize",
         "chat", "REWRITE", "main", "experiment", "final_index", "pipeline", "PIPELINES")
EXPERIMENTS = {2: ["words 100/0", "words 100/25", "words 200/50"],
               3: ["sections", "sections + header"], 4: ["BM25", "hybrid"], 5: ["rerank"]}
PIPELINES = ["baseline"] + [name for names in EXPERIMENTS.values() for name in names]
DEV_IDS = ["q20", "q15", "q11", "q27", "q07", "q06", "q12", "q16", "q10", "q26", "q30", "q22",
           "q17"]
HELD_OUT_IDS = ["q28", "q02", "q14", "q19", "q03", "q18", "q25", "q08", "q09", "q24", "q01",
                "q04", "q21"]
VERDICTS = ("beats the noise", "worse", "no real change")
METRICS = ("recall@1", "recall@3", "recall@5", "mrr", "ranks")


# ---------------------------------------------------------------------------------------------
# Loading the learner's files


def given(name):
    """One of the given files, index.py or evals.py, imported under its own name (as tune.py's
    `from index import ...` does), once per check run."""
    if name in sys.modules and getattr(sys.modules[name], "__file__", "").startswith(str(work_dir())):
        return sys.modules[name]
    path = work_dir() / f"{name}.py"
    if not path.is_file():
        fail(f"I can't find work/llm-retrieval-tuning/{name}.py, given code that tune.py imports. "
             f"Copy it back from modules/llm-retrieval-tuning/starter/{name}.py (you don't change "
             "it in this module).", see=SEARCH)
    if str(work_dir()) not in sys.path:
        sys.path.insert(0, str(work_dir()))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except Exception as err:  # noqa: BLE001 - explained to the learner
        del sys.modules[name]
        fail(f"work/llm-retrieval-tuning/{name}.py crashed while loading: {type(err).__name__}: "
             f"{err}. It's given code: copy it back from modules/llm-retrieval-tuning/starter/"
             f"{name}.py.", see=SEARCH)
    return module


def solution():
    """Load tune.py fresh, after the given files it imports."""
    index_module = given("index")
    evals_module = given("evals")
    for module, names in ((index_module, ("chunk_lesson", "build_index", "search", "pack",
                                          "make_chunks", "search_text", "split_sentences")),
                          (evals_module, ("split", "load_test_set", "first_relevant_rank",
                                          "coin_chance", "flips"))):
        for name in names:
            if not hasattr(module, name):
                fail(f"work/llm-retrieval-tuning/{module.__name__}.py has no {name}(). It's given "
                     f"code, and this module doesn't change it: copy it back from "
                     f"modules/llm-retrieval-tuning/starter/{module.__name__}.py.", see=SEARCH)
    module = load_solution(FILE)
    for name in GIVEN:
        if not hasattr(module, name):
            fail(f"Your tune.py has no {name} any more. It came with the starter file: keep it as "
                 "it was (the report and your functions use it).", see=PROJECT)
    for name, value in SETTINGS.items():
        mine = getattr(module, name, None)
        if mine != value:
            fail(f"Keep {name} = {value!r} as the starter has it (yours: {mine!r}). The lesson's "
                 "numbers, and these checks, use the starter's settings.", see=PROJECT)
    return module


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None:
        source = (work_dir() / FILE).read_text()
        if re.search(rf"^[ \t]+def {name}\(", source, re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of the "
                 f"code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your tune.py. Keep the `def {name}(...)` "
             "line from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def run(module, name, *args, task, see, **kwargs):
    """Call one of the learner's functions; "not written yet" and crashes become kind messages."""
    func = get_function(module, name)
    shown = ", ".join([short(a) for a in args] + [f"{k}={short(v)}" for k, v in kwargs.items()])
    try:
        return func(*args, **kwargs)
    except NotImplementedError as err:
        import traceback

        raised_in = traceback.extract_tb(err.__traceback__)[-1].name
        if raised_in not in (name, "<module>"):
            fail(f"{name}() calls {raised_in}(), which isn't written yet. Write {raised_in}() "
                 "first: the lesson's tasks go in order.", see=see)
        fail(f"{name}() isn't written yet. {task} asks you to replace its "
             "`raise NotImplementedError` line with your code.", see=see)
    except FriendlyFailure:
        raise
    except Exception as err:  # noqa: BLE001 - explained to the learner
        fail(f"{name}({shown}) crashed with {type(err).__name__}: {err}. Try the same call at the "
             "prompt, `uv run python -i work/llm-retrieval-tuning/tune.py`, to see the whole "
             "traceback.", see=see)


def short(value) -> str:
    if isinstance(value, dict) and "chunks" in value and "vectors" in value:
        return "index"
    if callable(value):
        return getattr(value, "__name__", "a function")
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


# ---------------------------------------------------------------------------------------------
# The test set, the corpus and the baseline index (built once per check run)


def dev_cases() -> list[dict]:
    evals_module = given("evals")
    dev, _ = evals_module.split(evals_module.load_test_set())
    return [case for case in dev if case["lesson"]]


def held_out_cases() -> list[dict]:
    evals_module = given("evals")
    _, held_out = evals_module.split(evals_module.load_test_set())
    return [case for case in held_out if case["lesson"]]


def lessons() -> list[dict]:
    return given("index").load_lessons()


_baseline = None


def baseline_index():
    """The baseline: the course's 800-character chunks, embedded (once per check run)."""
    global _baseline
    if _baseline is None:
        index_module = given("index")
        chunks = index_module.chunk_all(index_module.chunk_lesson)
        if len(chunks) != 256:
            fail(f"index.py's chunk_lesson() cut the lessons into {len(chunks)} chunks, not 256. "
                 "index.py is given code: copy it back from "
                 "modules/llm-retrieval-tuning/starter/index.py.", see=SEARCH)
        _baseline = index_module.build_index(chunks)
    return _baseline


def ids(chunks) -> list[str]:
    return [chunk["id"] for chunk in chunks]


def chunk_list(got, name, see):
    """The learner's result must be a list of chunk dictionaries."""
    if not isinstance(got, list):
        fail(f"{name} should give back a list of chunks, but gave back {type(got).__name__}.",
             see=see)
    for item in got:
        if isinstance(item, tuple):
            fail(f"{name} gave back (score, chunk) pairs, like search() does. Give back only the "
                 "chunks: `[chunk for score, chunk in search(...)]`.", see=see)
        if not isinstance(item, dict) or "id" not in item:
            fail(f"{name} should give back chunk dictionaries (with an \"id\", a \"lesson\", a "
                 f"\"text\"...), but one item is {short(item)}.", see=see)
    return got


# ---------------------------------------------------------------------------------------------
# The reference, computed here in the same run


def ref_pack(pieces, size, sep):
    texts, current = [], ""
    for piece in pieces:
        if current and len(current) + len(sep) + len(piece) > size:
            texts.append(current)
            current = piece
        elif current:
            current = current + sep + piece
        else:
            current = piece
    if current:
        texts.append(current)
    return texts


def ref_words(lesson, size, overlap) -> list[str]:
    words = lesson["text"].split()
    texts, start = [], 0
    while True:
        texts.append(" ".join(words[start:start + size]))
        if start + size >= len(words):
            return texts
        start += size - overlap


def ref_sections(lesson) -> list[tuple[str, str]]:
    sections, heading, lines, in_code = [], lesson["title"], [], False
    for line in lesson["text"].splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
        if not in_code and re.match(r"#{1,6} ", line):
            if "\n".join(lines).strip():
                sections.append((heading, "\n".join(lines).strip()))
            heading, lines = line.lstrip("#").strip(), []
        lines.append(line)
    if "\n".join(lines).strip():
        sections.append((heading, "\n".join(lines).strip()))
    return sections


def ref_split_sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text) if s]


def ref_section_chunks(lesson, max_chars=800, header=False, sep=" ") -> list[dict]:
    out = []
    for heading, text in ref_sections(lesson):
        pieces = [text] if len(text) <= max_chars else ref_pack(ref_split_sentences(text), max_chars, sep)
        out += [(heading, piece) for piece in pieces]
    chunks = []
    for n, (heading, piece) in enumerate(out):
        chunk = {"id": f"{lesson['slug']}#{n}", "lesson": lesson["slug"], "title": lesson["title"],
                 "track": lesson["track"], "text": piece}
        if header:
            chunk["header"] = f"{lesson['title']} › {heading}"
        chunks.append(chunk)
    return chunks


def ref_search_text(chunk):
    return chunk["header"] + "\n\n" + chunk["text"] if chunk.get("header") else chunk["text"]


def ref_tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def ref_bm25_index(chunks):
    counts = [Counter(ref_tokens(ref_search_text(c))) for c in chunks]
    lengths = [sum(c.values()) for c in counts]
    df = Counter()
    for c in counts:
        df.update(c.keys())
    return {"counts": counts, "lengths": lengths, "average": sum(lengths) / len(lengths), "df": df,
            "n": len(chunks)}


def ref_bm25_scores(bm25, query, k1=1.5, b=0.75):
    scores = []
    for count, length in zip(bm25["counts"], bm25["lengths"]):
        score = 0.0
        for term in set(ref_tokens(query)):
            tf = count[term]
            if tf:
                df = bm25["df"][term]
                idf = math.log(1 + (bm25["n"] - df + 0.5) / (df + 0.5))
                score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / bm25["average"]))
        scores.append(score)
    return scores


def ref_rrf(rankings, k=60):
    fused = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            fused[chunk_id] = fused.get(chunk_id, 0) + 1 / (k + rank)
    return sorted(fused, key=lambda chunk_id: fused[chunk_id], reverse=True)


def ref_vector(index, question, k):
    return [chunk for _, chunk in given("index").search(index, question, k)]


def ref_bm25_search(index, question, k):
    scores = ref_bm25_scores(ref_bm25_index(index["chunks"]), question)
    order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    return [index["chunks"][i] for i in order if scores[i] > 0][:k]


def ref_hybrid(index, question, k):
    by_id = {chunk["id"]: chunk for chunk in index["chunks"]}
    fused = ref_rrf([ids(ref_vector(index, question, 50)), ids(ref_bm25_search(index, question, 50))])
    return [by_id[i] for i in fused[:k]]


def ref_rerank(question, candidates):
    from course.embeddings import load_reranker

    scores = load_reranker().predict([(question, ref_search_text(c)) for c in candidates])
    order = sorted(range(len(candidates)), key=lambda i: scores[i], reverse=True)
    return [candidates[i] for i in order]


def ref_rank(chunks, case):
    for rank, chunk in enumerate(chunks, start=1):
        if chunk["lesson"] == case["lesson"] and case["phrase"] in chunk["text"]:
            return rank
    return None


def ref_found(ranks, k=5):
    return {i: r is not None and r <= k for i, r in ranks.items()}


def ref_coin(fixed, broken):
    n = fixed + broken
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(max(fixed, broken), n + 1)) / 2 ** n)


def ref_verdict(before, after, k=5):
    b, a = ref_found(before, k), ref_found(after, k)
    fixed = sorted(i for i in b if not b[i] and a.get(i))
    broken = sorted(i for i in b if b[i] and not a.get(i))
    if ref_coin(len(fixed), len(broken)) < 0.05:
        return fixed, broken, "beats the noise" if len(fixed) > len(broken) else "worse"
    return fixed, broken, "no real change"


def close(a, b, tolerance=1e-9) -> bool:
    return isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) <= tolerance


# ---------------------------------------------------------------------------------------------
# results.json, the experiment log


def read_results(task, see) -> dict:
    """work/llm-retrieval-tuning/results.json, which tune.py writes, with kind messages."""
    path = work_dir() / "results.json"
    if not path.is_file():
        fail("There's no work/llm-retrieval-tuning/results.json yet. It's the experiment log "
             f"tune.py writes: once {task} is written, run "
             "`uv run python work/llm-retrieval-tuning/tune.py`, then commit results.json with "
             "your code.", see=see)
    try:
        log = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as err:
        fail(f"work/llm-retrieval-tuning/results.json isn't valid JSON ({err}). tune.py writes it: "
             "run `uv run python work/llm-retrieval-tuning/tune.py` again, and don't edit it by "
             "hand.", see=see)
    if not isinstance(log, dict) or not isinstance(log.get("dev"), dict):
        fail("work/llm-retrieval-tuning/results.json doesn't look like the log tune.py writes "
             "(it has no \"dev\" results). Run `uv run python work/llm-retrieval-tuning/tune.py` "
             "again, and don't edit it by hand.", see=see)
    return log


HELD_OUT_AGAIN = (
    "`tune.py --held-out` writes the held-out results once, so don't edit them by hand. If a "
    "mistake in your code (not a wish to tune more) spoiled them, delete the \"held_out\" part of "
    "results.json, fix the code, run `uv run python work/llm-retrieval-tuning/tune.py --held-out` "
    "again, and commit results.json.")


def check_entry(name, entry, expected_ids, see, before=None, chunks=None, again=None):
    """One recorded result: its metrics match its own ranks, it covers the right questions, and
    (for a comparison) its flips and verdict follow from the ranks."""
    again = again or ("Run `uv run python work/llm-retrieval-tuning/tune.py` again (it records "
                      "every result), and commit the new results.json.")
    # A result that doesn't add up was edited by hand, or written by a measure() with a bug.
    either = ("Either results.json was edited by hand, or your measure() works it out wrong "
              "(make sure Task 1's checks pass). ")
    if not isinstance(entry, dict) or any(key not in entry for key in METRICS):
        fail(f"results.json's {name!r} result is missing some of {', '.join(METRICS)}. " + again,
             see=see)
    ranks = entry["ranks"]
    if not isinstance(ranks, dict) or sorted(ranks) != sorted(expected_ids):
        fail(f"results.json's {name!r} result has ranks for {sorted(ranks) if isinstance(ranks, dict) else ranks!r:.120}, "
             f"but it should have one for each of the {len(expected_ids)} questions with a lesson "
             "in that set. " + again, see=see)
    for k in (1, 3, 5):
        want = sum(1 for r in ranks.values() if r is not None and r <= k) / len(ranks)
        if not close(entry[f"recall@{k}"], want, 1e-6):
            fail(f"results.json's {name!r} result says recall@{k} is {entry[f'recall@{k}']!r}, but "
                 f"its own ranks give {want:.4f}. " + either + again, see=see)
    want = sum(1 / r for r in ranks.values() if r is not None) / len(ranks)
    if not close(entry["mrr"], want, 1e-6):
        fail(f"results.json's {name!r} result says its MRR is {entry['mrr']!r}, but its own ranks "
             f"give {want:.4f}. " + either + again, see=see)
    if chunks is not None and entry.get("chunks") != chunks:
        fail(f"results.json's {name!r} result was measured on {entry.get('chunks')} chunks, but "
             f"the chunker for it gives {chunks}. Either your chunker changed after that run, "
             "or it doesn't pass its own check yet (fix that first). " + again, see=see)
    if before is not None:
        fixed, broken, want = ref_verdict(before, ranks)
        if entry.get("verdict") not in VERDICTS or entry.get("fixed") != fixed or entry.get("broken") != broken:
            fail(f"results.json's {name!r} result doesn't have the flips and verdict its ranks give "
                 f"(fixed {fixed}, broken {broken}: {want}). " + again, see=see)
        if entry["verdict"] != want:
            fail(f"results.json records {name!r} as {entry['verdict']!r}, but with {len(fixed)} "
                 f"fixed and {len(broken)} broken at recall@5 it's {want!r}. Run tune.py again "
                 "once your verdict() passes its check, and commit the new results.json.", see=see)


def check_experiments(task, see):
    """The results of one task's experiments, in results.json."""
    log = read_results(f"Task {task}", see)
    baseline = log["dev"].get("baseline")
    if baseline is None:
        fail("results.json has no \"baseline\" result. Run "
             "`uv run python work/llm-retrieval-tuning/tune.py` (it measures the baseline first), "
             "and commit results.json.", see=TASK1)
    for name in EXPERIMENTS[task]:
        if name not in log["dev"]:
            fail(f"results.json has no {name!r} result yet. Once Task {task} is written, run "
                 "`uv run python work/llm-retrieval-tuning/tune.py`: it runs every experiment "
                 "you've written and records each one. Then commit results.json.", see=see)
    return log


# ---------------------------------------------------------------------------------------------
# The fake model


@contextlib.contextmanager
def fake(script=None):
    """The course's fake model, with LLM_BASE_URL, LLM_API_KEY and LLM_MODEL pointing at it
    (as `uv run course live` sets them, they beat any .env)."""
    names = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
    saved = {name: os.environ.get(name) for name in names}
    with fake_llm(script, api_key=KEY) as llm:
        os.environ.update(LLM_BASE_URL=llm.base_url, LLM_API_KEY=KEY, LLM_MODEL=MODEL)
        try:
            yield llm
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value

