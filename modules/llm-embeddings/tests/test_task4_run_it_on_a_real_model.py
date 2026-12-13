"""Run it on a real model"""

import re

import numpy as np
from _checks import (
    ENV, HOSTED, TASK4, TWO_MODELS, explain_crash, hosted_transport, run_hosted, solution,
)

from course.embeddings import embed as course_embed
from course.testing import (
    expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail, fake_llm,
)

SLUG = "llm-embeddings"
RUN_IT = f"uv run course live {SLUG}"
TEXTS = ["How do I undo a commit?", "git revert makes a new commit",
         "A dictionary maps keys to values.", "pytest runs every test function."]
# A fake whose only embedding model has a name the checks chose, so the learner's code must send
# the model it was given.
SCRIPT = {"model": "course-model", "embedding_models": ["check-embed"], "default": {"text": "Hi."}}


def expect_vectors(what, got, texts, why=""):
    if got is None:
        fail(f"{what} gave back None, which means no `return` line ran. Return the vectors, as a "
             "NumPy array: return np.array(vectors).", see=HOSTED)
    if isinstance(got, list):
        fail(f"{what} gave back a Python list. Give back a NumPy array: return np.array(vectors).",
             see=HOSTED)
    got = np.asarray(got, dtype=np.float32)
    if got.ndim != 2 or got.shape[0] != len(texts):
        fail(f"{what} gave back an array of shape {got.shape}, but it should have one row per text: "
             f"({len(texts)}, numbers per vector).", see=HOSTED)
    norms = np.linalg.norm(got, axis=1)
    if not np.allclose(norms, 1, atol=1e-3):
        fail(f"{what}: the rows have lengths {np.round(norms, 2).tolist()}, but each should be 1. "
             "Not every provider sends vectors of length 1, so divide each by its length: "
             f"vector / np.linalg.norm(vector).{why}", see=HOSTED)
    want = course_embed(texts)
    if got.shape[1] == want.shape[1]:
        agreement = np.sum(got * want, axis=1)
        if not np.all(agreement > 0.99):
            fail(f"{what}: the vectors aren't in the order of the texts. A provider may send them "
                 "in any order, so put each one where its \"index\" says: "
                 f"vectors[item.get(\"index\", 0)] = ...{why}", see=HOSTED)


def test_embed_hosted_sends_one_request():
    """embed_hosted() sends every text in one request, with the model it's given"""
    module = solution()
    with fake_llm(SCRIPT, api_key="course-test-key") as llm:
        what, got, error = run_hosted(module, llm.base_url, "check-embed", TEXTS)
        sent = list(llm.embedding_requests)
        others = [r for r in llm.requests if r["path"] != "/v1/embeddings"]
    if others:
        fail(f"{what} sent a request to {others[0]['path']}, but embeddings go to "
             "/embeddings under the base URL: post(client, \"/embeddings\", body).", see=HOSTED)
    if error is not None and not sent:
        explain_crash(what, error, HOSTED)
    if not sent:
        fail(f"{what} sent nothing to the embeddings API. Send one request with "
             "post(client, \"/embeddings\", {\"model\": model, \"input\": texts}).", see=HOSTED)
    if len(sent) > 1:
        fail(f"{what} sent {len(sent)} requests for {len(TEXTS)} texts. Send them all in ONE "
             "request: \"input\" takes a list. Every request counts against a free tier's limit.",
             see=HOSTED)
    body = sent[0]["body"] or {}
    if sent[0]["status"] == 404 and body.get("model") != "check-embed":
        fail(f"{what} asked for the model {body.get('model')!r}, but it was given 'check-embed'. "
             "Send the model parameter: {\"model\": model, \"input\": texts}.", see=HOSTED)
    if body.get("input") != TEXTS:
        fail(f"{what} sent \"input\": {str(body.get('input'))[:120]}, but it should send the list "
             "of texts, as it is: {\"model\": model, \"input\": texts}.", see=HOSTED)
    if error is not None:
        explain_crash(what, error, HOSTED)
    expect_vectors(what, got, TEXTS)


def test_embed_hosted_orders_and_normalises():
    """embed_hosted() puts each vector at its index, at length 1, whatever order the provider sends"""
    module = solution()
    with fake_llm(SCRIPT, api_key="course-test-key") as llm:
        what, got, error = run_hosted(module, llm.base_url, "check-embed", TEXTS,
                                      transport=hosted_transport(scale=2.5, reverse=True))
    if error is not None:
        explain_crash(what, error, HOSTED)
    expect_vectors(what, got, TEXTS, why=" (This check's provider sends the vectors last first, "
                   "and 2.5 times too long, as some real providers might.)")


def test_embed_hosted_reads_gemini_replies():
    """embed_hosted() reads a reply shaped like Gemini's: no "index" on the first item, no "usage" at all"""
    module = solution()
    with fake_llm(SCRIPT, api_key="course-test-key") as llm:
        what, got, error = run_hosted(module, llm.base_url, "check-embed", TEXTS,
                                      transport=hosted_transport(gemini=True))
    if isinstance(error, KeyError) and error.args == ("index",):
        fail(f"{what} crashed with KeyError: 'index'. This check's provider answers as Gemini "
             "does: its first item has no \"index\" at all, because the value is 0, and some "
             "OpenAI-compatible providers leave out a field that holds its default value. Read "
             "fields that may be missing with .get: item.get(\"index\", 0).", see=HOSTED)
    if isinstance(error, KeyError) and error.args == ("usage",):
        fail(f"{what} crashed with KeyError: 'usage'. Gemini sends no \"usage\" with its "
             "embeddings, and this check's provider answers as Gemini does. embed_hosted() "
             "doesn't need it: leave it out (or read it with data.get(\"usage\")).", see=HOSTED)
    if error is not None:
        explain_crash(what, error, HOSTED)
    expect_vectors(what, got, TEXTS, why=" (This check's provider answers as Gemini does: no "
                   "\"index\" on the first item, and no \"usage\".)")


def test_embed_hosted_reports_api_errors():
    """when the API says no, embed_hosted() raises SearchError with its message"""
    module = solution()
    with fake_llm(SCRIPT, api_key="course-test-key") as llm:
        what, got, error = run_hosted(module, llm.base_url, "no-such-model", TEXTS)
    if error is None:
        fail(f"{what} gave back {str(got)[:80]}, but the API answered 404 (no such model). Send "
             "the request with post(...), which raises SearchError for an error status.",
             see=HOSTED)
    if type(error).__name__ != "SearchError" or "404" not in str(error):
        fail(f"{what} crashed with {type(error).__name__}: {str(error)[:200]}. When the API says "
             "no, it should raise SearchError with the status and the API's message: send the "
             "request with post(client, \"/embeddings\", body), which does that for you.",
             see=HOSTED)


def test_env_stays_out_of_git():
    """your .env file (and any real key) stays out of Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=[f"work/{SLUG}"])


def test_live_run_is_committed():
    """live_run.json is committed: your hosted embeddings ran on a real model"""
    record = expect_live_run(SLUG, min_calls=2, see=TASK4)
    ok = [c for c in record["calls"] if c.get("status") == 200]
    embedded = [c for c in ok if str(c.get("path") or "").endswith("/embeddings")]
    if len(embedded) < 2:
        paths = sorted({str(c.get("path")) for c in ok})
        fail(f"Your live run has {len(embedded)} successful call(s) to an /embeddings endpoint "
             f"(it called {', '.join(paths)}), and this task needs 2: compare.py's request with "
             "the lesson's chunks, and the one with the questions. Check that LLM_EMBED_MODEL in "
             f"the .env at the top of the course folder is an embedding model, run `{RUN_IT}` "
             "again, and commit the new live_run.json.", see=TASK4)
    sizes = [int(m.group(1)) for c in embedded
             if (m := re.match(r"(\d+) vectors?", str(c.get("reply_preview") or "")))]
    if sizes and max(sizes) < 2:
        fail("In your live run, each request to the embeddings API got back one vector. "
             "compare.py sends every chunk in one request, and the provider should send one vector "
             "for each. With Gemini, use LLM_EMBED_MODEL=gemini-embedding-001: "
             "gemini-embedding-2 joins every input into ONE vector. Run "
             f"`{RUN_IT}` again, and commit the new live_run.json.", see=TWO_MODELS)
