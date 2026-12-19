"""Make the Q&A bot find the right chunks: measure its search on the dev set, try changes, and
keep only what the numbers support.

Run every experiment you've written so far, on the dev set:

    uv run python work/llm-retrieval-tuning/tune.py

Once, at the very end of Task 5, score the held-out set:

    uv run python work/llm-retrieval-tuning/tune.py --held-out

Task 6 rewrites each question with a model (start the fake model first, see the lesson):

    uv run python work/llm-retrieval-tuning/tune.py --rewrite
"""

import json
import math
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

import httpx
from dotenv import load_dotenv

from course.embeddings import load_reranker  # Task 5: the cross-encoder, loaded once
from evals import (coin_chance, first_relevant_rank, flips, load_test_set, mean_reciprocal_rank,
                   recall_at_k, split, standard_error)
from index import (build_index, chunk_all, chunk_lesson, load_lessons, make_chunks, pack, search,
                   search_text, show, split_sentences)

HERE = Path(__file__).parent  # work/llm-retrieval-tuning/
ROOT = HERE.parent.parent  # the course folder
load_dotenv(HERE / ".env")  # this module's settings: the course's fake model
load_dotenv(ROOT / ".env")  # the course folder's: your real model (Task 6)

RESULTS = HERE / "results.json"  # the experiment log: every result, as tune.py records it
SEARCH_K = 10  # how far down the search results to look for the relevant chunk
WORD_SETTINGS = [(100, 0), (100, 25), (200, 50)]  # Task 2: (size, overlap), in words
SECTION_CHARS = 800  # Task 3: the longest section chunk, in characters
SEPARATOR = " › "  # Task 3: goes between the lesson's title and the heading, in a header
K1 = 1.5  # Task 4: BM25's term-frequency saturation
B = 0.75  # Task 4: BM25's length normalisation
RRF_K = 60  # Task 4: reciprocal rank fusion's constant
DEPTH = 50  # Task 4: how many results of each search go into the fusion
CANDIDATES = 20  # Task 5: how many first-stage results the reranker reads
SECOND_MODEL = "sentence-transformers/all-MiniLM-L6-v2"  # Task 7 (optional)

# Task 6: the system prompt for rewriting a question into a search query.
REWRITE = (
    "You turn a learner's question about a programming course (Git and Python basics) into a "
    "search query for the course's lessons. Use the words a lesson that answers it would use: "
    "the commands, functions and technical terms. Reply with the query only, on one line, "
    "3 to 10 words, with no quotes and no explanation.")


# ---------------------------------------------------------------------------------------------
# Your code. Replace each `raise NotImplementedError` with your own.


def vector_search(index, question, k):
    """Task 1: the k chunks closest in meaning to the question, best first: search()'s results
    without their scores."""
    raise NotImplementedError


def measure(index, cases, search_fn=vector_search, k=SEARCH_K):
    """Task 1: search for each case's question with search_fn(index, question, k), and find the
    rank of its first relevant chunk. Give back {"recall@1", "recall@3", "recall@5", "mrr",
    "ranks"}, where "ranks" is {case id: rank or None}."""
    raise NotImplementedError


def chunk_words(lesson, size, overlap):
    """Task 2: cut the lesson's text into chunks of `size` words; each chunk starts `overlap`
    words before the end of the one before. Give back make_chunks(lesson, texts)."""
    raise NotImplementedError


def verdict(before, after, k=5):
    """Task 2: compare two measure() results' "ranks" on the same cases, at recall@k. Give back
    "beats the noise", "worse" or "no real change"."""
    raise NotImplementedError


def split_sections(lesson):
    """Task 3: cut the lesson's text at its Markdown headings (not at a # line inside a code
    block). Give back a list of (heading, text) pairs, in order."""
    raise NotImplementedError


def chunk_sections(lesson, max_chars=SECTION_CHARS, header=False):
    """Task 3: one chunk per section; a section longer than max_chars is cut into pieces of whole
    sentences. With header=True, each chunk also gets a "header": the lesson's title, SEPARATOR,
    then the section's heading."""
    raise NotImplementedError


def bm25_index(chunks):
    """Task 4: count the words of every chunk's search_text(), once. Give back {"counts": a
    Counter per chunk, "lengths": a length per chunk, "average": the average length,
    "df": a Counter of how many chunks each word is in, "n": the number of chunks}."""
    raise NotImplementedError


def bm25_scores(bm25, query, k1=K1, b=B):
    """Task 4: the BM25 score of every chunk for the query: a list of numbers, in chunk order."""
    raise NotImplementedError


def bm25_search(index, question, k):
    """Task 4: the k chunks with the highest BM25 scores (index["bm25"]), best first, leaving out
    chunks that score 0."""
    raise NotImplementedError


def rrf(rankings, k=RRF_K):
    """Task 4: reciprocal rank fusion. rankings is a list of rankings, each a list of chunk ids,
    best first. Give back every id, sorted by its fused score, best first."""
    raise NotImplementedError


def hybrid_search(index, question, k):
    """Task 4: vector_search and bm25_search, DEPTH results each, fused with rrf(): the top k
    chunks."""
    raise NotImplementedError


def rerank_search(index, question, k, first_stage=vector_search):
    """Task 5: take CANDIDATES chunks from first_stage, score each (question, search text) pair
    with the reranker, and give back the k best, best first."""
    raise NotImplementedError


def final_choice():
    """Task 5: your final pipeline, picked before you score the held-out set. Give back a pair:
    the name of one experiment, as the report writes it (like "hybrid"), and one line on why."""
    raise NotImplementedError


def rewrite_query(question):
    """Task 6: ask the model (chat(), with REWRITE as the system prompt) to rewrite the question
    as a search query. Give back the query: its first line, without quotes, or the question if
    the reply is empty."""
    raise NotImplementedError


def rewritten_cases(cases):
    """Task 6: a copy of each case, with its question rewritten by rewrite_query()."""
    raise NotImplementedError


def second_model_result(chunks, cases):
    """Task 7 (optional): measure the reranked pipeline (rerank_search) on the cases, with the chunks
    embedded by SECOND_MODEL instead of bge."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Ready-made: words for BM25, the model call, the experiment log and the report


def tokenize(text):
    """The words of a text for BM25: lower case, letters and digits only."""
    return re.findall(r"[a-z0-9]+", text.lower())


class ModelError(Exception):
    """The settings are missing, or the model API said no."""


TRIES = 6  # how many times chat() sends a rate-limited (429) request before giving up


def settings():
    """LLM_BASE_URL, LLM_API_KEY and LLM_MODEL, from the environment (.env, see the lesson)."""
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise ModelError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                         "work/llm-retrieval-tuning/ (see the lesson).")
    return os.environ["LLM_BASE_URL"].rstrip("/"), os.environ["LLM_API_KEY"], os.environ["LLM_MODEL"]


def chat(messages):
    """Send messages to the model; give back the reply's text. A rate-limited request (429) is
    sent again, after the wait the API asks for (Retry-After), or 2, 4, 8... seconds."""
    base_url, key, model = settings()
    body = {"model": model, "messages": messages, "temperature": 0}
    for attempt in range(1, TRIES + 1):
        response = httpx.post(f"{base_url}/chat/completions", json=body, timeout=60,
                              headers={"Authorization": f"Bearer {key}"})
        if response.status_code != 429 or attempt == TRIES:
            break
        try:
            wait = float(response.headers["Retry-After"])
        except (KeyError, ValueError):
            wait = 2 ** attempt
        print(f"rate-limited (429): waiting {wait:g} seconds, then trying again", file=sys.stderr)
        time.sleep(wait)
    if response.is_error:
        raise ModelError(f"the model API answered {response.status_code}: {response.text}")
    return response.json()["choices"][0]["message"]["content"] or ""


def load_results():
    """results.json, or an empty log if there isn't one yet."""
    if RESULTS.is_file():
        return json.loads(RESULTS.read_text(encoding="utf-8"))
    return {"dev": {}}


def save_results(results):
    RESULTS.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


def missing_phrases(chunks, cases):
    """The cases whose phrase is in no chunk of their lesson: a cut fell in the middle of it."""
    return [case["id"] for case in cases
            if not any(chunk["lesson"] == case["lesson"] and case["phrase"] in chunk["text"]
                       for chunk in chunks)]


def line(name, result):
    """The report's lines for one result: recall@5 with its standard error, recall@1 and MRR,
    then, for a comparison, the flips at recall@5 and the verdict."""
    n = len(result["ranks"])
    r5 = result["recall@5"]
    text = (f"{name:<18} recall@5 {r5:.2f} ± {standard_error(r5, n):.2f}   "
            f"recall@1 {result['recall@1']:.2f}   MRR {result['mrr']:.2f}")
    if "chunks" in result:
        text += f"   {result['chunks']} chunks"
    if "verdict" in result:
        fixed = ", ".join(result["fixed"]) or "none"
        broken = ", ".join(result["broken"]) or "none"
        text += f"\n{'':<18} fixed {fixed}; broken {broken}: {result['verdict']}"
    return text


def found(ranks, k):
    """{case id: True if its relevant chunk is in the top k}."""
    return {case_id: rank is not None and rank <= k for case_id, rank in ranks.items()}


def experiment(results, name, index, cases, search_fn, baseline):
    """Measure one setting on the dev set, compare it with the baseline, record it, print it."""
    result = measure(index, cases, search_fn)
    result["fixed"], result["broken"] = flips(found(baseline["ranks"], 5), found(result["ranks"], 5))
    result["verdict"] = verdict(baseline["ranks"], result["ranks"])
    result["chunks"] = len(index["chunks"])
    results["dev"][name] = result
    save_results(results)
    print(line(name, result))
    cut = missing_phrases(index["chunks"], cases)
    if cut:
        print(f"{'':<18} no chunk holds the whole phrase of {', '.join(cut)}")
    return result


def final_index():
    """The index of Tasks 4 and 5: sections with headers (Task 3), with BM25 counts (Task 4)."""
    index = build_index(chunk_all(chunk_sections, header=True))
    index["bm25"] = bm25_index(index["chunks"])
    return index


PIPELINES = ["baseline", *(f"words {size}/{overlap}" for size, overlap in WORD_SETTINGS),
             "sections", "sections + header", "BM25", "hybrid", "rerank"]


def pipeline(name):
    """The index and the search function of one experiment in the report, by its name."""
    if name not in PIPELINES:
        raise ValueError(f"no experiment called {name!r}")
    if name == "baseline":
        return build_index(chunk_all(chunk_lesson)), vector_search
    for size, overlap in WORD_SETTINGS:
        if name == f"words {size}/{overlap}":
            return build_index(chunk_all(chunk_words, size=size, overlap=overlap)), vector_search
    if name == "sections":
        return build_index(chunk_all(chunk_sections)), vector_search
    searches = {"sections + header": vector_search, "BM25": bm25_search, "hybrid": hybrid_search,
                "rerank": rerank_search}
    return final_index(), searches[name]


def chosen():
    """final_choice()'s pipeline name, or None (and why not) if it isn't one of PIPELINES."""
    choice = final_choice()
    pair = isinstance(choice, tuple) and len(choice) == 2
    if not pair or not all(isinstance(part, str) for part in choice):
        print(f"final_choice() gave back {choice!r}, but it should give back a pair: the name of "
              "the experiment you pick and one line on why, like `return \"hybrid\", \"...\"`.")
        return None
    name = choice[0]
    if name not in PIPELINES:
        print(f"final_choice() picked {name!r}, which isn't an experiment in the report. Pick one "
              f"of: {', '.join(PIPELINES)}.")
        return None
    return name


def answerable(cases):
    return [case for case in cases if case["lesson"]]


def run_dev(results, dev):
    """Every experiment, task by task, until one isn't written yet."""
    print(f"The dev set: {len(dev)} questions with a lesson\n")
    try:
        index = build_index(chunk_all(chunk_lesson))
        baseline = measure(index, dev)
    except NotImplementedError:
        print("Task 1 isn't written yet: write vector_search() and measure() first.")
        return 1
    baseline["chunks"] = len(index["chunks"])
    results["dev"]["baseline"] = baseline
    save_results(results)
    print(line("baseline", baseline))
    task = 2
    try:
        print()
        for size, overlap in WORD_SETTINGS:
            index = build_index(chunk_all(chunk_words, size=size, overlap=overlap))
            experiment(results, f"words {size}/{overlap}", index, dev, vector_search, baseline)
        task = 3
        print()
        index = build_index(chunk_all(chunk_sections))
        experiment(results, "sections", index, dev, vector_search, baseline)
        index = build_index(chunk_all(chunk_sections, header=True))
        experiment(results, "sections + header", index, dev, vector_search, baseline)
        task = 4
        print()
        index["bm25"] = bm25_index(index["chunks"])
        experiment(results, "BM25", index, dev, bm25_search, baseline)
        experiment(results, "hybrid", index, dev, hybrid_search, baseline)
        task = 5
        print()
        experiment(results, "rerank", index, dev, rerank_search, baseline)
        task = 7
        print()
        result = second_model_result(index["chunks"], dev)
        rerank = results["dev"]["rerank"]  # Task 7 compares with rerank, not the baseline
        result["fixed"], result["broken"] = flips(found(rerank["ranks"], 5), found(result["ranks"], 5))
        result["verdict"] = verdict(rerank["ranks"], result["ranks"])
        results["dev"]["second model"] = result
        save_results(results)
        print(line("second model", result) + "\n" + f"{'':<18} compared with rerank")
    except NotImplementedError:
        print(f"Task {task}{' (optional)' if task == 7 else ''} isn't written yet.")
    return 0


def run_held_out(results, held_out):
    """Score the held-out set: the baseline and your final pipeline (final_choice()), once."""
    if "held_out" in results:
        print("You've already scored the held-out set: its results are in results.json. Look at "
              "it once, at the end: a second look, after more tuning, makes it a dev set. (Only "
              "if a mistake in your code spoiled the first run: delete the \"held_out\" part of "
              "results.json, fix the code, and run this again.)")
        return 1
    try:
        name = chosen()
        if name is None:
            return 1
        index, search_fn = pipeline(name)
        baseline = measure(build_index(chunk_all(chunk_lesson)), held_out)
        final = measure(index, held_out, search_fn)
    except NotImplementedError:
        print("Finish Tasks 1 to 5 first, final_choice() too: the held-out set is scored at the "
              "very end.")
        return 1
    final["fixed"], final["broken"] = flips(found(baseline["ranks"], 5), found(final["ranks"], 5))
    final["verdict"] = verdict(baseline["ranks"], final["ranks"])
    results["held_out"] = {"pipeline": name, "why": final_choice()[1], "baseline": baseline,
                           "final": final}
    save_results(results)
    print(f"The held-out set: {len(held_out)} questions with a lesson, scored once")
    print(f"Your final pipeline: {name}\n")
    print(line("baseline", baseline))
    print(line("final", final))
    return 0


def run_rewrite(results, dev):
    """Task 6: your final pipeline (final_choice()) with and without rewriting each question."""
    try:
        name = chosen()
        if name is None:
            return 1
        index, search_fn = pipeline(name)
        plain = measure(index, dev, search_fn)
    except NotImplementedError:
        print("Finish Tasks 1 to 5 first, final_choice() too: the rewritten questions go through "
              "your final pipeline.")
        return 1
    try:
        rewritten = rewritten_cases(dev)
    except NotImplementedError:
        print("Task 6 isn't written yet: write rewrite_query() and rewritten_cases().")
        return 1
    for case, new in zip(dev, rewritten):
        print(f"{case['id']}: {case['question']}\n     -> {new['question']}")
    result = measure(index, rewritten, search_fn)
    result["fixed"], result["broken"] = flips(found(plain["ranks"], 5), found(result["ranks"], 5))
    result["verdict"] = verdict(plain["ranks"], result["ranks"])
    results["dev"]["rewritten queries"] = result
    save_results(results)
    print()
    print(line("as asked", plain))
    print(line("rewritten", result))
    return 0


def main(args):
    dev, held_out = split(load_test_set())
    results = load_results()
    if "--held-out" in args:
        return run_held_out(results, answerable(held_out))
    if "--rewrite" in args:
        try:
            return run_rewrite(results, answerable(dev))
        except ModelError as err:
            print(f"The model call failed: {err}")
            return 1
    return run_dev(results, answerable(dev))


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    sys.exit(main(sys.argv[1:]))
