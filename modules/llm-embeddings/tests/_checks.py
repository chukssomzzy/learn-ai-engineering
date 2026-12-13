"""Shared helpers for this module's task checks (not a test file itself).

The learner's search.py runs the course's embedding model (BAAI/bge-small-en-v1.5, pinned), as
the lesson does. Loading PyTorch takes seconds, so the file is loaded ONCE per check run and the
vectors it gives are kept: every check reuses them. Checks never embed the whole corpus: they
use a few sentences, one lesson, or vectors written by hand. The hosted half (Task 4) talks to
the course's fake model server, whose /v1/embeddings gives real vectors from the same model.

Embeddings differ in their last digits from one CPU to another, so checks compare rankings and
use margins, never exact floats.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys

from course.testing import FriendlyFailure, fail, load_solution

try:
    import numpy as np
except ImportError:  # explained by solution(), so every check says the same useful thing
    np = None

FILE = "search.py"
SLUG = "llm-embeddings"
PINNED = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"  # course.embeddings.REVISION
MODEL_NAME = "BAAI/bge-small-en-v1.5"
DIMENSIONS = 384
KEY = "course-test-key"

# Lesson anchors
WHAT = "lesson.md#what-an-embedding-is"
DIMS = "lesson.md#dimensions"
MODEL = "lesson.md#the-model-downloaded-once-pinned-on-the-cpu"
EMBEDDING = "lesson.md#embedding-a-sentence"
NUMPY = "lesson.md#numpy-arrays-in-five-minutes"
COSINE = "lesson.md#cosine-similarity-and-the-dot-product"
RANKING = "lesson.md#ranking-chunks"
CHUNKING = "lesson.md#chunking-a-lesson"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
HOSTED = "lesson.md#hosted-embeddings"
TWO_MODELS = "lesson.md#two-models-two-spaces"
PROVIDERS = "lesson.md#real-providers-for-embeddings"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-embed-a-sentence"
TASK2 = "lesson.md#task-2-rank-chunks-by-similarity"
TASK3 = "lesson.md#task-3-chunk-whole-lessons"
TASK4 = "lesson.md#task-4-run-it-on-a-real-model"
TASK5 = "lesson.md#task-5-recommend-related-lessons"

# Which task each function belongs to, for "not written yet" messages.
OWNER = {"load_model": ("Task 1", TASK1), "embed": ("Task 1", TASK1),
         "cosine": ("Task 2", TASK2), "rank": ("Task 2", TASK2), "search": ("Task 2", TASK2),
         "chunk_lesson": ("Task 3", TASK3), "embed_hosted": ("Task 4", TASK4),
         "related_lessons": ("Task 5", TASK5)}
GIVEN = ("SearchError", "load_lessons", "preview", "connect", "post", "MODEL_NAME", "MAX_CHARS",
         "SAMPLE_CHUNKS", "LESSONS_FILE", "SentenceTransformer", "np", "cache")
CHUNK_KEYS = ["id", "lesson", "title", "track", "text"]

_loaded: dict = {}
_vectors: dict = {}


# ---------------------------------------------------------------------------------------------
# Loading the learner's file, once per check run


def solution():
    """search.py, loaded once per check run (loading PyTorch takes seconds), with its
    SentenceTransformer watched, so a check can see how load_model() called it."""
    if "module" in _loaded:
        return _loaded["module"]
    if np is None:
        fail("NumPy, PyTorch and sentence-transformers aren't installed. In the course folder, "
             "run `uv sync --group retrieval`, then check again.", see=MODEL)
    try:  # share the CPU fairly when several checks run at once (as course.embeddings does)
        import torch

        from course.embeddings import threads
        torch.set_num_threads(threads())
    except ImportError:
        pass
    # Watch SentenceTransformer BEFORE the file runs, so a model made while it loads (a stray
    # test line at the bottom, or SentenceTransformer(...) outside load_model) is seen too.
    calls = []
    try:
        import sentence_transformers
    except ImportError:  # the file's own import fails below, and is explained there
        sentence_transformers = None
    real = getattr(sentence_transformers, "SentenceTransformer", None)

    def watched(*args, **kwargs):
        calls.append((args, kwargs, sys._getframe(1).f_code.co_name))
        return real(*args, **kwargs)

    if real is not None:
        sentence_transformers.SentenceTransformer = watched
    try:
        module = load_solution(FILE)
    except FriendlyFailure as failure:
        m = re.search(r"No module named '(\w+)'", failure.friendly)
        if m:
            fail(f"Your file crashed while loading: No module named '{m.group(1)}'. In the course "
                 "folder run `uv sync --group retrieval`, and run your code with "
                 "`uv run python ...`.", see=MODEL)
        raise
    finally:
        if real is not None:
            sentence_transformers.SentenceTransformer = real
    for name in GIVEN:
        if not hasattr(module, name):
            fail(f"Your search.py has no {name}. It came with the starter file: keep it as it was. "
                 "(To get the starter back, copy it from modules/llm-embeddings/starter/search.py.)",
                 see=PROJECT)
    if real is not None:
        module.SentenceTransformer = watched
    _loaded["module"] = module
    _loaded["calls"] = calls
    _loaded["while_loading"] = list(calls)  # models made while the file was being read
    return module


def source_of(module) -> str:
    path = getattr(module, "__file__", None)
    try:
        return open(path).read() if path else ""
    except OSError:
        return ""


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None:
        if re.search(rf"^[ \t]+def {name}\(", source_of(module), re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of the "
                 f"code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your file. Keep the `def {name}(...)` line "
             "from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def raised_in(exc):
    """The name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def call_learner(what, func, *args, **kwargs):
    """func(*args, **kwargs) -> (value, error). A NotImplementedError is explained."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            return func(*args, **kwargs), None
    except NotImplementedError as exc:
        where = raised_in(exc) or ""
        task, see = OWNER.get(where, ("", PROJECT))
        fail(f"{what} uses {where}(), which isn't written yet. Replace its `raise "
             f"NotImplementedError` line with your code{' (' + task + ')' if task else ''}.", see=see)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, judged by the caller
        return None, exc


def explain_crash(what, exc, see):
    """Fail with the best explanation of an error the learner's code raised by accident."""
    message = str(exc)
    head = f"{what} crashed with {type(exc).__name__}: {message[:500]}\n"
    if "couldn't connect to 'https://huggingface.co'" in message or "cached files" in message:
        fail(head + "The model couldn't be found on this computer. Run `uv run course models` "
             "once while you're online, and load exactly the pinned revision: "
             "SentenceTransformer(MODEL_NAME, revision=REVISION, device=\"cpu\").", see=MODEL)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        name = m.group(1) if m else ""
        if name in ("np", "numpy", "SentenceTransformer", "httpx", "cache", "json"):
            fail(head + f"Keep the import lines at the top of the file, as the starter has them: "
                 f"{name} comes from there.", see=PROJECT)
    if isinstance(exc, TypeError) and "unsupported operand type(s) for @" in message:
        fail(head + "`@` works on NumPy arrays, not on Python lists. Keep vectors as the arrays "
             "embed() gives back (model.encode(...) returns one), or wrap a list in np.array(...).",
             see=NUMPY)
    if isinstance(exc, (TypeError, KeyError)) and ("string indices" in message or "'text'" in message):
        fail(head + "A chunk is a dictionary: its text is chunk[\"text\"].", see=RANKING)
    if type(exc).__name__ == "SearchError":
        fail(head + "The embeddings API said no: read its message above.", see=HOSTED)
    fail(head + f"Try the same call yourself: `uv run python -i work/{SLUG}/search.py`, then call "
         "it and read the error from the bottom up.", see=READING)


# ---------------------------------------------------------------------------------------------
# Task 1: the model and embed()


def expect_revision(module):
    if not hasattr(module, "REVISION"):
        fail("I can't find REVISION in your file. Keep the line `REVISION = ...` from the starter, "
             "at the very left edge.", see=TASK1)
    revision = module.REVISION
    if revision is None:
        fail("REVISION is still None. Task 1 asks you to set it to the model's commit id on "
             f"Hugging Face, as text: REVISION = \"{PINNED}\".", see=TASK1)
    if revision == "main":
        fail("REVISION is \"main\": that's a branch, which moves whenever the model's owners "
             "change something, and then every score would move too. Pin one commit: "
             f"REVISION = \"{PINNED}\".", see=MODEL)
    if revision != PINNED:
        fail(f"REVISION is {revision!r}, but the course's model is pinned at the commit "
             f"\"{PINNED}\". Copy it exactly, in quotes.", see=MODEL)


def get_model(module):
    """load_model(), checked: the pinned model, on the CPU, loaded once."""
    expect_revision(module)
    load_model = get_function(module, "load_model")
    expect_not_loaded_while_reading()
    calls = _loaded["calls"]
    model, error = call_learner("load_model()", load_model)
    if calls:
        args, kwargs, _ = calls[0]
        name = args[0] if args else kwargs.get("model_name_or_path")
        if name != MODEL_NAME:
            fail(f"load_model() loads {name!r}, but the course's model is MODEL_NAME, "
                 f"\"{MODEL_NAME}\": SentenceTransformer(MODEL_NAME, revision=REVISION, "
                 "device=\"cpu\").", see=MODEL)
        if kwargs.get("revision") != PINNED:
            got = kwargs.get("revision")
            fail(("load_model() doesn't pin the revision" if got is None else
                  f"load_model() asks for revision={got!r}") +
                 ". Without it you get whatever the model is today, and the checks run offline "
                 "with only the pinned one. Pass it: SentenceTransformer(MODEL_NAME, "
                 "revision=REVISION, device=\"cpu\").", see=MODEL)
        device = kwargs.get("device", args[2] if len(args) > 2 else None)
        if str(device) != "cpu":  # "cpu", or torch.device("cpu"), whose str() is "cpu"
            fail("load_model() doesn't say device=\"cpu\". Without it, sentence-transformers picks "
                 "a GPU if it finds one (on a Mac, \"mps\"), and the numbers come out a little "
                 "different from everyone else's. Add device=\"cpu\".", see=MODEL)
    if error is not None:
        explain_crash("load_model()", error, MODEL)
    if model is None:
        fail("load_model() gave back None, which means no `return` line ran. Return the model: "
             "return SentenceTransformer(MODEL_NAME, revision=REVISION, device=\"cpu\").",
             see=FUNCTIONS_SECTION)
    if not hasattr(model, "encode"):
        fail(f"load_model() gave back {type(model).__name__}, not a model made with "
             "SentenceTransformer(...). Return SentenceTransformer(MODEL_NAME, "
             "revision=REVISION, device=\"cpu\").", see=MODEL)
    if not calls:
        fail(f"load_model() gave back a model, but it didn't make it with SentenceTransformer(...) "
             "as the starter imports it. Return SentenceTransformer(MODEL_NAME, "
             "revision=REVISION, device=\"cpu\"), using the starter's import line as it is.",
             see=MODEL)
    again, _ = call_learner("load_model()", load_model)
    if again is not model:
        fail("Calling load_model() twice loaded the model twice. Keep `@cache` on the line just "
             "above `def load_model():`: then the first call loads it, and later calls give back "
             "the same model at once.", see=MODEL)
    return model


def expect_not_loaded_while_reading():
    """Fail if search.py made the model while it was being read, before any check called it."""
    made = _loaded.get("while_loading") or []
    if not made:
        return
    if any(caller == "<module>" for _, _, caller in made):
        fail("Your search.py makes the model with SentenceTransformer(...) outside load_model, "
             "on a line at the left edge (like `MODEL = SentenceTransformer(...)`). That line runs "
             "as soon as the file is read, before anything calls load_model(). Make the model "
             "inside load_model instead, `return SentenceTransformer(MODEL_NAME, "
             "revision=REVISION, device=\"cpu\")` with `@cache` above it, and delete the line "
             "outside.", see=TRY)
    fail("Your search.py loaded the model while it was being read, before any check called "
         "load_model(). A line outside your functions, at the left edge, runs as soon as the file "
         "is read: usually a test line left at the bottom, like `print(embed([...]).shape)`. "
         "Delete it, and try things at the `>>>` prompt instead (see Try your function).",
         see=TRY)


def learner_embed(module, texts, see=TASK1):
    """embed(texts), checked (an array, one row of length 1 per text) and kept for this run."""
    key = tuple(texts)
    if key in _vectors:
        return _vectors[key]
    embed = get_function(module, "embed")
    what = f"embed({list(texts)!r:.80})"
    vectors, error = call_learner(what, embed, list(texts))
    if error is not None:
        explain_crash(what, error, see)
    if vectors is None:
        fail(f"{what} gave back None. Return the vectors: return model.encode(texts, "
             "normalize_embeddings=True).", see=FUNCTIONS_SECTION)
    if isinstance(vectors, list):
        fail(f"{what} gave back a Python list. Give back the NumPy array that model.encode(...) "
             "makes (no .tolist()): `@` and the other array operations need it.", see=NUMPY)
    if not isinstance(vectors, np.ndarray):
        fail(f"{what} gave back {type(vectors).__name__}, but it should be the NumPy array that "
             "model.encode(texts, normalize_embeddings=True) gives back.", see=EMBEDDING)
    if vectors.shape != (len(texts), DIMENSIONS):
        hint = (" With one row per text: pass the whole list to model.encode, not one text."
                if vectors.ndim == 1 else "")
        fail(f"{what} gave back an array of shape {vectors.shape}, but for {len(texts)} texts it "
             f"should be ({len(texts)}, {DIMENSIONS}): one row of {DIMENSIONS} numbers per text."
             + hint, see=DIMS)
    norms = np.linalg.norm(vectors, axis=1)
    if not np.allclose(norms, 1, atol=1e-3):
        fail(f"{what}: the rows have lengths {np.round(norms, 3).tolist()}, but each should be 1. "
             "Ask the model for normalised vectors: model.encode(texts, normalize_embeddings=True).",
             see=COSINE)
    _vectors[key] = vectors
    return vectors


# ---------------------------------------------------------------------------------------------
# Task 2: scores and rankings


def as_float(value):
    """A score as a float, or None if it isn't one number."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if np is not None and isinstance(value, np.ndarray) and value.size == 1:
        return float(value.reshape(-1)[0])
    if np is not None and isinstance(value, np.generic):
        return float(value)
    return None


def check_pairs(what, got, chunks, k, see):
    """got must be a list of k (score, chunk) pairs, best first. Gives back [(score, id)]."""
    if got is None:
        fail(f"{what} gave back None, which means no `return` line ran. Return the pairs: "
             "return pairs[:k].", see=FUNCTIONS_SECTION)
    if not isinstance(got, (list, tuple)):
        fail(f"{what} gave back {type(got).__name__}, but it should be a list of (score, chunk) "
             "pairs, best first.", see=RANKING)
    ids = {id(c) for c in chunks}
    out = []
    for item in got:
        if not (isinstance(item, (list, tuple)) and len(item) == 2):
            fail(f"{what} gave back {item!r:.120} in its list, but each item should be a pair, "
                 "(score, chunk): the score first, then the chunk dictionary.", see=RANKING)
        score, chunk = item
        if isinstance(score, dict) and as_float(chunk) is not None:
            fail(f"{what} gave back pairs as (chunk, score). Put the score first: (score, chunk).",
                 see=RANKING)
        if isinstance(chunk, str):
            fail(f"{what} gave back {chunk!r:.40} in a pair, but the pair should hold the chunk "
                 "dictionary itself (its id, lesson, title, track and text), so the caller can "
                 "print any of them: (score, chunk).", see=RANKING)
        if not isinstance(chunk, dict) or id(chunk) not in ids:
            fail(f"{what} gave back a pair with {chunk!r:.80} in it, which isn't one of the "
                 "chunks it was given. Each pair is (score, chunk), with the chunk from the list.",
                 see=RANKING)
        number = as_float(score)
        if number is None:
            fail(f"{what} gave back the score {score!r:.80}, but a score is one number. "
                 "float(score) turns a NumPy number into a plain float.", see=RANKING)
        out.append((number, chunk["id"]))
    if len(out) != k:
        fail(f"{what} gave back {len(out)} pair(s), but it should give back k={k}: the k best. "
             "Use the parameter k, as in pairs[:k].", see=RANKING)
    scores = [s for s, _ in out]
    if scores != sorted(scores, reverse=True):
        lowest_first = scores == sorted(scores)
        fail(f"{what} gave back scores {[round(s, 3) for s in scores]}, " +
             ("lowest first. The best match is the HIGHEST score: sort with reverse=True."
              if lowest_first else "not best first. Sort the pairs by score, highest first."),
             see=RANKING)
    return out


# ---------------------------------------------------------------------------------------------
# Task 3: the chunker, as the shared contract says (docs/AUTHORING.md)


def reference_chunks(text, max_chars=800):
    """The contract's chunker: split on blank lines, pack whole paragraphs, never cut one."""
    out, current = [], []
    for paragraph in text.split("\n\n"):
        if current and len("\n\n".join(current + [paragraph])) > max_chars:
            out.append("\n\n".join(current))
            current = []
        current.append(paragraph)
    if current:
        out.append("\n\n".join(current))
    return out


def get_chunks(module, lesson, max_chars=None):
    chunk_lesson = get_function(module, "chunk_lesson")
    shown = f"chunk_lesson({lesson['slug']!r} lesson" + (f", max_chars={max_chars})" if max_chars else ")")
    args = (lesson,) if max_chars is None else (lesson, max_chars)
    got, error = call_learner(shown, chunk_lesson, *args)
    if error is not None:
        if isinstance(error, TypeError) and "positional argument" in str(error):
            fail(f"{shown} crashed: {error}. Keep the def line as the starter has it: "
                 "def chunk_lesson(lesson, max_chars=MAX_CHARS):", see=FUNCTIONS_SECTION)
        explain_crash(shown, error, TASK3)
    if got is None:
        fail(f"{shown} gave back None, which means no `return` line ran. Return the list of "
             "chunks.", see=FUNCTIONS_SECTION)
    if not isinstance(got, list):
        fail(f"{shown} gave back {type(got).__name__}, but it should be a list of chunk "
             "dictionaries.", see=CHUNKING)
    for i, chunk in enumerate(got):
        if isinstance(chunk, str):
            fail(f"{shown} gave back a list of strings. Each chunk is a dictionary: "
                 "{\"id\": ..., \"lesson\": ..., \"title\": ..., \"track\": ..., \"text\": ...}.",
                 see=CHUNKING)
        if not isinstance(chunk, dict):
            fail(f"{shown}: item {i} is {type(chunk).__name__}, but each chunk is a dictionary.",
                 see=CHUNKING)
        if sorted(chunk) != sorted(CHUNK_KEYS):
            missing = [k for k in CHUNK_KEYS if k not in chunk]
            extra = [k for k in chunk if k not in CHUNK_KEYS]
            fail(f"{shown}: a chunk has the keys {list(chunk)}, but it should have exactly "
                 f"{CHUNK_KEYS}" + (f" (missing: {', '.join(missing)})" if missing else "")
                 + (f" (not wanted: {', '.join(map(str, extra))})" if extra else "")
                 + ". Later modules store and print these five.", see=CHUNKING)
    return got


def expect_metadata(shown, got, lesson):
    for n, chunk in enumerate(got):
        want_id = f"{lesson['slug']}#{n}"
        if chunk["id"] != want_id:
            hint = (" Count from 0: enumerate(...) starts at 0." if chunk["id"] == f"{lesson['slug']}#{n + 1}"
                    else "")
            fail(f"{shown}: chunk {n} has the id {chunk['id']!r}, but it should be {want_id!r}: "
                 f"the lesson's slug, #, then the chunk's number in that lesson.{hint}",
                 see=CHUNKING)
        for key, field in (("lesson", "slug"), ("title", "title"), ("track", "track")):
            if chunk[key] != lesson[field]:
                fail(f"{shown}: chunk {n} has \"{key}\": {chunk[key]!r}, but it should be the "
                     f"lesson's {field}, {lesson[field]!r}: lesson[\"{field}\"].", see=CHUNKING)
        if not isinstance(chunk["text"], str):
            fail(f"{shown}: chunk {n}'s text is {type(chunk['text']).__name__}, not a string: join "
                 "the paragraphs back together with \"\\n\\n\".join(...).", see=CHUNKING)


def explain_chunk_texts(shown, lesson, got_texts, max_chars=800):
    """Fail with what went wrong when the learner's chunk texts aren't the contract's."""
    want = reference_chunks(lesson["text"], max_chars)
    if got_texts == want:
        return
    text = lesson["text"]
    if len(got_texts) != len(want):
        head = f"{shown} gave {len(got_texts)} chunk(s), but it should give {len(want)}. "
    else:
        head = f"{shown} gave the right number of chunks ({len(want)}), but not the right texts. "
    if "\n\n".join(got_texts) != text:
        if [t.strip() for t in got_texts] == [t.strip() for t in want]:
            fail(head + "Your chunks have spaces or newlines trimmed (strip()). Keep each "
                 "paragraph exactly as it is: join them with \"\\n\\n\".join(...), nothing more.",
                 see=CHUNKING)
        if "\n".join(got_texts) == text or " ".join(got_texts) == text or "".join(got_texts) == text:
            fail(head + "Your chunks, put back together, don't give the lesson's text: some "
                 "paragraphs were cut in two. Split ONLY on blank lines, "
                 "lesson[\"text\"].split(\"\\n\\n\"), and never cut a paragraph, even a long one.",
                 see=CHUNKING)
        if any(t not in text for t in got_texts):
            fail(head + "Some of your chunks aren't pieces of the lesson's text. Split on blank "
                 "lines, lesson[\"text\"].split(\"\\n\\n\"), and join a chunk's paragraphs again "
                 "with \"\\n\\n\".join(...), exactly that, so no text is lost or changed.",
                 see=CHUNKING)
        fail(head + "Your chunks, joined with \"\\n\\n\", should give back the lesson's whole text "
             "exactly: every paragraph once, in order, none cut, none repeated (no overlap). "
             "Split on blank lines and pack whole paragraphs.", see=CHUNKING)
    longest = max(got_texts, key=len)
    if len(longest) > max_chars and "\n\n" in longest:
        fail(head + f"One of your chunks is {len(longest)} characters long and holds several "
             f"paragraphs: a paragraph that would take a chunk past {max_chars} characters starts "
             "a new chunk.", see=CHUNKING)
    for a, b in zip(got_texts, got_texts[1:]):
        first = b.split("\n\n")[0]
        if len(a) + 2 + len(first) <= max_chars:
            exact = len(a) + 2 + len(first) == max_chars
            fail(head + "You started a new chunk too early: the next paragraph still fitted ("
                 f"{len(a) + 2 + len(first)} characters with the \\n\\n between them, and the "
                 f"most is {max_chars})." + (" Exactly max_chars is allowed: start a new chunk "
                                             "only when the chunk would be MORE than max_chars "
                                             "(>, not >=)." if exact else
                                             " Count the \\n\\n that joins them, and start a new "
                                             "chunk only when it would go past max_chars."),
                 see=CHUNKING)
    fail(head + "Pack whole paragraphs into each chunk until the next one would take it past "
         f"{max_chars} characters (counting the \\n\\n between them).", see=CHUNKING)


# ---------------------------------------------------------------------------------------------
# Task 4: the hosted embeddings API, through the course's fake model


def hosted_transport(scale=1.0, reverse=False, gemini=False):
    """An httpx transport to the fake model that, like some real providers, can send the
    vectors back at another length (scale) or in another order (reverse; `index` stays right).
    gemini=True answers as Gemini's OpenAI-compatible endpoint did on 2026-12-13: no "index" on
    the item whose index is 0 (protobuf leaves out a field at its default) and no "usage"."""
    import httpx

    class Transport(httpx.BaseTransport):
        def __init__(self):
            self.inner = httpx.HTTPTransport()

        def handle_request(self, request):
            response = self.inner.handle_request(request)
            if not request.url.path.endswith("/embeddings") or response.status_code != 200:
                return response
            response.read()
            data = json.loads(response.content)
            for item in data["data"]:
                item["embedding"] = [x * scale for x in item["embedding"]]
            if reverse:
                data["data"].reverse()
            if gemini:
                data.pop("usage", None)
                for item in data["data"]:
                    if item.get("index") == 0:
                        del item["index"]
            return httpx.Response(200, json=data, headers={"Content-Type": "application/json"})

        def close(self):
            self.inner.close()

    return Transport()


def run_hosted(module, base_url, model, texts, transport=None):
    """embed_hosted(client, model, texts) with a client for the fake. Gives back (value, error)."""
    import httpx

    embed_hosted = get_function(module, "embed_hosted")
    what = f"embed_hosted(client, {model!r}, {len(texts)} texts)"
    with httpx.Client(base_url=base_url, timeout=60, transport=transport,
                      headers={"Authorization": f"Bearer {KEY}"}) as client:
        value, error = call_learner(what, embed_hosted, client, model, list(texts))
    return what, value, error
