"""The course's local models, for checks and the fake model server (modules 31 onwards).

    from course.embeddings import embed, DIMENSIONS

    vectors = embed(["How do I undo a commit?", "git revert makes a new commit"])
    vectors.shape                         # (2, 384), each row normalised to length 1
    float(vectors[0] @ vectors[1])        # cosine similarity, since the rows are normalised

The embedding model is sentence-transformers with BAAI/bge-small-en-v1.5 at a pinned revision,
on the CPU, so a check scores text exactly as the lessons do. Module 35 (retrieval tuning) adds
two more, each pinned too: a cross-encoder reranker (`load_reranker()`) and a second embedding
model (`load_second_model()`, or `embed(texts, model=SECOND_MODEL)`). `embed_cached()` keeps
vectors on disk, so re-chunking the corpus never embeds an unchanged chunk twice.

The models download once into the Hugging Face cache; `uv run course models` fetches the ones the
started modules need ahead of time (CI does, then grades with HF_HUB_OFFLINE=1). Nothing here
imports torch until a model is asked for, so modules that never embed anything never pay for it.

The frozen corpus that modules 31-36 search is data/course-lessons.jsonl (see data/README.md):
`load_corpus()` reads it.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sqlite3
import sys
import threading
from contextlib import closing
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from course.testing import FriendlyFailure

COURSE_ROOT = Path(__file__).resolve().parents[2]
CORPUS_FILE = COURSE_ROOT / "data" / "course-lessons.jsonl"


@dataclass(frozen=True)
class HubModel:
    """A model on the Hugging Face Hub, pinned to one commit, and the files the course reads."""

    name: str          # the course's short name, used in curriculum.toml's needs_models
    repo: str          # the Hub repo id
    revision: str      # the repo's commit (https://huggingface.co/api/models/<repo>, "sha")
    files: tuple[str, ...]
    about_mb: int      # the download, roughly, for messages
    what: str          # how messages describe it


MODEL = "BAAI/bge-small-en-v1.5"
# The model repo's commit on huggingface.co (https://huggingface.co/api/models/BAAI/bge-small-en-v1.5,
# "sha", last modified 2024-02-22), so a change upstream never moves a score.
REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
DIMENSIONS = 384
# The files sentence-transformers reads: the safetensors weights only, not the repo's copies in
# pytorch_model.bin and onnx/, which would triple the download.
FILES = ["config.json", "config_sentence_transformers.json", "model.safetensors", "modules.json",
         "sentence_bert_config.json", "special_tokens_map.json", "tokenizer.json",
         "tokenizer_config.json", "vocab.txt", "1_Pooling/config.json", "README.md"]

# Module 35's reranker, a cross-encoder: it reads a query and a chunk together and scores how well
# the chunk answers it (a raw score, higher is better; not a probability). The owner chose
# "cross-encoder/ms-marco-MiniLM-L-6-v2" (2026-12-17); the Hub has since renamed the repo to this
# id and redirects the old one here, so the canonical name is pinned. Commit of 2026-08-09.
RERANKER = "cross-encoder/ms-marco-MiniLM-L6-v2"
RERANKER_REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
RERANKER_FILES = ["config.json", "model.safetensors", "special_tokens_map.json", "tokenizer.json",
                  "tokenizer_config.json", "vocab.txt", "README.md"]

# Module 35's optional task: a second embedding model to compare with bge (384 numbers too).
# Commit of 2026-06-01.
SECOND_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
SECOND_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
SECOND_DIMENSIONS = 384
SECOND_FILES = FILES  # the same sentence-transformers layout

# Every model the course uses, by the short name curriculum.toml's needs_models lists. The order
# is fixed: CI's cache key lists the models in it.
MODELS: dict[str, HubModel] = {m.name: m for m in (
    HubModel("embedder", MODEL, REVISION, tuple(FILES), 130, "embedding model"),
    HubModel("reranker", RERANKER, RERANKER_REVISION, tuple(RERANKER_FILES), 92, "reranker"),
    HubModel("second-embedder", SECOND_MODEL, SECOND_REVISION, tuple(SECOND_FILES), 92,
             "second embedding model"),
)}
EMBEDDING_MODELS = {MODEL: DIMENSIONS, SECOND_MODEL: SECOND_DIMENSIONS}

# Set this to choose how many CPU threads torch uses (default: a share of the CPUs; see threads()).
THREADS_VARIABLE = "COURSE_TORCH_THREADS"
# Set this to keep embed_cached()'s vectors somewhere else (default: .cache/course-embeddings/ in
# the course folder, which .gitignore ignores).
CACHE_VARIABLE = "COURSE_EMBEDDINGS_CACHE"

_lock = threading.Lock()
_vectors: dict[str, object] = {}  # text -> its vector (a read-only numpy row), for this process
_other_vectors: dict[str, dict[str, object]] = {}  # the same, for each other embedding model


def threads() -> int:
    """How many threads torch may use: $COURSE_TORCH_THREADS if set, else a quarter of the CPUs
    (at least 1), so four pytest-xdist workers embedding at once don't fight over the cores."""
    given = os.environ.get(THREADS_VARIABLE, "").strip()
    if given.isdigit() and int(given) > 0:
        return int(given)
    return max(1, (os.cpu_count() or 1) // 4)


def _offline() -> bool:
    return os.environ.get("HF_HUB_OFFLINE", "").strip().upper() in ("1", "ON", "YES", "TRUE")


def hub_model(name: str = "embedder") -> HubModel:
    """A model by its short name ("embedder", "reranker", "second-embedder") or its repo id."""
    for m in MODELS.values():
        if name in (m.name, m.repo):
            return m
    raise ValueError(f"No course model called {name!r}: the models are "
                     f"{', '.join(MODELS)} ({', '.join(m.repo for m in MODELS.values())}).")


def cached_path(name: str = "embedder") -> Path | None:
    """The folder holding a pinned model in the Hugging Face cache, or None if it isn't there.
    Never touches the network."""
    try:
        from huggingface_hub import try_to_load_from_cache
    except ImportError:
        return None
    m = hub_model(name)
    found = [try_to_load_from_cache(m.repo, f, revision=m.revision) for f in m.files]
    if not all(isinstance(f, str) for f in found):
        return None
    return Path(found[0]).parent


def download(name: str = "embedder") -> Path:
    """Fetch a pinned model's files into the Hugging Face cache (only those not there yet), and
    return their folder. Fails kindly when it can't."""
    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        raise FriendlyFailure(_not_installed()) from None
    m = hub_model(name)
    try:
        return Path(snapshot_download(m.repo, revision=m.revision, allow_patterns=list(m.files)))
    except Exception as err:  # noqa: BLE001 - any failure here is "couldn't download"
        raise FriendlyFailure(_cant_download(err, m)) from None


# PyTorch and sentence-transformers live in the `retrieval` dependency group, which isn't
# installed by default (about 1 GB): `course start` installs it for a module that needs it.
INSTALL_COMMAND = "uv sync --group retrieval"
INTEL_MAC_MESSAGE = (
    "The retrieval modules (31 onwards: embeddings, vector databases, RAG, evals) run PyTorch on "
    "your computer, and PyTorch no longer makes builds for Intel Macs, so they can't run on this "
    "one. Do them in a GitHub Codespace instead (free tier: on your repository's page on GitHub, "
    "Code, then Codespaces, then Create codespace), or on an Apple-silicon Mac, Linux or Windows "
    "computer. Your work so far comes with you: commit and push it first. Modules up to 30 work "
    "on this Mac as before.")


def intel_mac() -> bool:
    """Whether this Python runs as an Intel (x86_64) Mac's, where PyTorch has no builds. (A
    Python running under Rosetta on an Apple-silicon Mac counts too: it gets no PyTorch either.)"""
    return sys.platform == "darwin" and platform.machine() == "x86_64"


def retrieval_installed() -> bool:
    """Whether the `retrieval` group's packages can be imported (without importing them)."""
    import importlib.util

    importlib.invalidate_caches()
    return all(importlib.util.find_spec(name) is not None
               for name in ("torch", "sentence_transformers"))


def _not_installed() -> str:
    return ("PyTorch and sentence-transformers aren't installed, so the embedding model can't "
            "run. (A plain `uv sync`, or rebuilding a Codespace, removes them.) In the course "
            f"folder, run `{INSTALL_COMMAND}`, then try again.")


def _cant_download(err: Exception, m: HubModel | None = None) -> str:
    m = m or MODELS["embedder"]
    detail = f"{type(err).__name__}: {str(err).strip().splitlines()[0] if str(err).strip() else ''}"
    if _offline():
        return (f"The {m.what} {m.repo} isn't on this computer yet, and HF_HUB_OFFLINE=1 "
                "stops it being downloaded. Run `uv run course models` once while you're online "
                f"(without HF_HUB_OFFLINE), then try again. ({detail})")
    return (f"I couldn't download the {m.what} {m.repo} (about {m.about_mb} MB) from "
            "huggingface.co. Check your internet connection, then run `uv run course models` to "
            "fetch it once; after that, checks never need the network. If huggingface.co is "
            f"down, try again later. ({detail})")


def _load(name: str):
    """Load a pinned model from the Hugging Face cache (downloading it first if it isn't there),
    on the CPU: a SentenceTransformer, or a CrossEncoder for the reranker."""
    if intel_mac():
        raise FriendlyFailure(INTEL_MAC_MESSAGE)
    try:
        import torch
        from sentence_transformers import CrossEncoder, SentenceTransformer
    except ImportError:
        raise FriendlyFailure(_not_installed()) from None
    try:  # no "Loading weights" progress bar in a learner's check output
        from transformers.utils import logging as transformers_logging

        transformers_logging.disable_progress_bar()
    except ImportError:
        pass
    torch.set_num_threads(threads())
    m = hub_model(name)
    folder = cached_path(name) or download(name)
    kind = CrossEncoder if m.name == "reranker" else SentenceTransformer
    try:
        return kind(str(folder), device="cpu", local_files_only=True)
    except Exception as err:  # noqa: BLE001 - a broken cache: say how to mend it
        raise FriendlyFailure(
            f"The {m.what} in {folder} wouldn't load ({type(err).__name__}: {err}). The "
            "download may be incomplete: delete that folder, run `uv run course models` while "
            "you're online, then try again.") from None


@lru_cache(maxsize=1)
def load_model():
    """The pinned embedding model (bge), a SentenceTransformer on the CPU, loaded once per process."""
    return _load("embedder")


@lru_cache(maxsize=1)
def load_second_model():
    """The pinned second embedding model (all-MiniLM-L6-v2), a SentenceTransformer on the CPU."""
    return _load("second-embedder")


@lru_cache(maxsize=1)
def load_reranker():
    """The pinned reranker (ms-marco-MiniLM-L6-v2), a sentence-transformers CrossEncoder on the
    CPU. `load_reranker().predict([(query, chunk), ...])` gives one score per pair (higher is a
    better answer); `.rank(query, chunks)` sorts them."""
    return _load("reranker")


def _numpy():
    try:
        import numpy as np  # comes with the retrieval group
    except ImportError:
        raise FriendlyFailure(INTEL_MAC_MESSAGE if intel_mac() else _not_installed()) from None
    return np


def _texts(texts) -> list[str]:
    if isinstance(texts, str):
        texts = [texts]
    texts = list(texts)
    if not all(isinstance(t, str) for t in texts):
        raise TypeError("embed() takes a list of strings")
    return texts


def _embedding_model(model: str) -> HubModel:
    m = hub_model(model)
    if m.repo not in EMBEDDING_MODELS:
        raise ValueError(f"{m.repo} isn't an embedding model: use {MODEL} or {SECOND_MODEL}.")
    return m


def embed(texts, model: str = MODEL):
    """Vectors for `texts` (a list of strings, or one string), as a numpy array of shape
    (len(texts), 384), each row normalised to length 1. No query instruction is added.

    `model` is the course's embedding model (bge, the default) or SECOND_MODEL (also by their
    short names, "embedder" and "second-embedder").

    Each text is embedded once per process: asking again for a text already seen is free, so
    checks may embed the whole corpus as often as they like."""
    np = _numpy()
    m = _embedding_model(model)
    texts = _texts(texts)
    with _lock:
        store = _vectors if m.repo == MODEL else _other_vectors.setdefault(m.repo, {})
        missing = list(dict.fromkeys(t for t in texts if t not in store))
        if missing:
            loaded = load_model() if m.repo == MODEL else load_second_model()
            new = loaded.encode(missing, batch_size=32, normalize_embeddings=True,
                                convert_to_numpy=True, show_progress_bar=False)
            for text, row in zip(missing, np.asarray(new, dtype=np.float32)):
                row = row.copy()
                row.flags.writeable = False
                store[text] = row
        if not texts:
            return np.zeros((0, EMBEDDING_MODELS[m.repo]), dtype=np.float32)
        return np.stack([store[t] for t in texts])


def cache_folder() -> Path:
    """Where embed_cached() keeps vectors: $COURSE_EMBEDDINGS_CACHE, or .cache/course-embeddings/
    in the course folder."""
    given = os.environ.get(CACHE_VARIABLE, "").strip()
    return Path(given) if given else COURSE_ROOT / ".cache" / "course-embeddings"


def text_key(text: str) -> str:
    """A text's key in the vector cache: the SHA-256 of its UTF-8 bytes, in hex."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def cache_file(model: str = MODEL, folder: Path | None = None) -> Path:
    """The SQLite file holding one model's cached vectors. Its name carries the model and its
    revision, so a new revision never reads an old one's vectors."""
    m = _embedding_model(model)
    return (folder or cache_folder()) / f"{m.repo.replace('/', '--')}@{m.revision}.sqlite"


def embed_cached(texts, model: str = MODEL, *, folder: Path | None = None):
    """The same vectors as embed(texts, model): float32, shape (len(texts), 384), rows of length
    1. But each one is also kept on disk, keyed by the model, its revision and the SHA-256 of the
    text, so a text embedded before, in any process, is read back instead of embedded again.
    Module 35 re-chunks the corpus many ways: only the chunks that changed are embedded.

    The vectors are in one SQLite file per model and revision, under `folder` (default
    cache_folder()). Delete the folder to start again."""
    np = _numpy()
    m = _embedding_model(model)
    texts = _texts(texts)
    dims = EMBEDDING_MODELS[m.repo]
    if not texts:
        return np.zeros((0, dims), dtype=np.float32)
    path = cache_file(m.repo, folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = {t: text_key(t) for t in texts}
    found: dict[str, object] = {}
    with closing(sqlite3.connect(path, timeout=60)) as db, db:  # commits, then closes
        db.execute("CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, vector BLOB NOT NULL)")
        wanted = list(dict.fromkeys(keys.values()))
        for start in range(0, len(wanted), 500):
            part = wanted[start:start + 500]
            rows = db.execute(f"SELECT key, vector FROM vectors WHERE key IN "
                              f"({','.join('?' * len(part))})", part)
            for key, blob in rows:
                row = np.frombuffer(blob, dtype=np.float32)
                if row.shape == (dims,):
                    found[key] = row
        missing = list(dict.fromkeys(t for t in texts if keys[t] not in found))
        if missing:
            new = embed(missing, m.repo)
            for text, row in zip(missing, new):
                found[keys[text]] = row
            db.executemany("INSERT OR REPLACE INTO vectors (key, vector) VALUES (?, ?)",
                           [(keys[t], np.ascontiguousarray(found[keys[t]], dtype=np.float32)
                             .tobytes()) for t in missing])
    return np.stack([found[keys[t]] for t in texts]).astype(np.float32, copy=True)


def load_corpus(path: Path | None = None) -> list[dict]:
    """The frozen lessons in data/course-lessons.jsonl: dicts with slug, title, track and text."""
    path = path or CORPUS_FILE
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def folder_size(folder: Path) -> int:
    """Bytes in `folder`'s files (following the Hugging Face cache's links to its blobs)."""
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
