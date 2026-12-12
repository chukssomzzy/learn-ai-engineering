"""The course's embedding model, for checks and the fake model server (modules 31 onwards).

    from course.embeddings import embed, DIMENSIONS

    vectors = embed(["How do I undo a commit?", "git revert makes a new commit"])
    vectors.shape                         # (2, 384), each row normalised to length 1
    float(vectors[0] @ vectors[1])        # cosine similarity, since the rows are normalised

It is sentence-transformers with BAAI/bge-small-en-v1.5 at a pinned revision, on the CPU, so a
check scores text exactly as the lessons do. The model (about 130 MB) downloads once into the
Hugging Face cache; `uv run course models` fetches it ahead of time (CI does, then grades with
HF_HUB_OFFLINE=1). Nothing here imports torch until a vector is asked for, so modules that never
embed anything never pay for it.

The frozen corpus that modules 31-36 search is data/course-lessons.jsonl (see data/README.md):
`load_corpus()` reads it.
"""

from __future__ import annotations

import json
import os
import platform
import sys
import threading
from functools import lru_cache
from pathlib import Path

from course.testing import FriendlyFailure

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
# Set this to choose how many CPU threads torch uses (default: a share of the CPUs; see threads()).
THREADS_VARIABLE = "COURSE_TORCH_THREADS"
CORPUS_FILE = Path(__file__).resolve().parents[2] / "data" / "course-lessons.jsonl"

_lock = threading.Lock()
_vectors: dict[str, object] = {}  # text -> its vector (a read-only numpy row), for this process


def threads() -> int:
    """How many threads torch may use: $COURSE_TORCH_THREADS if set, else a quarter of the CPUs
    (at least 1), so four pytest-xdist workers embedding at once don't fight over the cores."""
    given = os.environ.get(THREADS_VARIABLE, "").strip()
    if given.isdigit() and int(given) > 0:
        return int(given)
    return max(1, (os.cpu_count() or 1) // 4)


def _offline() -> bool:
    return os.environ.get("HF_HUB_OFFLINE", "").strip().upper() in ("1", "ON", "YES", "TRUE")


def cached_path() -> Path | None:
    """The folder holding the pinned model in the Hugging Face cache, or None if it isn't there.
    Never touches the network."""
    try:
        from huggingface_hub import try_to_load_from_cache
    except ImportError:
        return None
    found = [try_to_load_from_cache(MODEL, name, revision=REVISION) for name in FILES]
    if not all(isinstance(f, str) for f in found):
        return None
    return Path(found[0]).parent


def download() -> Path:
    """Fetch the pinned model's files into the Hugging Face cache (only those not there yet), and
    return their folder. Fails kindly when it can't."""
    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        raise FriendlyFailure(_not_installed()) from None
    try:
        return Path(snapshot_download(MODEL, revision=REVISION, allow_patterns=FILES))
    except Exception as err:  # noqa: BLE001 - any failure here is "couldn't download"
        raise FriendlyFailure(_cant_download(err)) from None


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


def _cant_download(err: Exception) -> str:
    detail = f"{type(err).__name__}: {str(err).strip().splitlines()[0] if str(err).strip() else ''}"
    if _offline():
        return (f"The embedding model {MODEL} isn't on this computer yet, and HF_HUB_OFFLINE=1 "
                "stops it being downloaded. Run `uv run course models` once while you're online "
                f"(without HF_HUB_OFFLINE), then try again. ({detail})")
    return (f"I couldn't download the embedding model {MODEL} (about 130 MB) from huggingface.co. "
            "Check your internet connection, then run `uv run course models` to fetch it once; "
            "after that, checks never need the network. If huggingface.co is down, try again "
            f"later. ({detail})")


@lru_cache(maxsize=1)
def load_model():
    """The pinned SentenceTransformer, on the CPU, loaded once per process."""
    if intel_mac():
        raise FriendlyFailure(INTEL_MAC_MESSAGE)
    try:
        import torch
        from sentence_transformers import SentenceTransformer
    except ImportError:
        raise FriendlyFailure(_not_installed()) from None
    try:  # no "Loading weights" progress bar in a learner's check output
        from transformers.utils import logging as transformers_logging

        transformers_logging.disable_progress_bar()
    except ImportError:
        pass
    torch.set_num_threads(threads())
    folder = cached_path() or download()
    try:
        return SentenceTransformer(str(folder), device="cpu", local_files_only=True)
    except Exception as err:  # noqa: BLE001 - a broken cache: say how to mend it
        raise FriendlyFailure(
            f"The embedding model in {folder} wouldn't load ({type(err).__name__}: {err}). The "
            "download may be incomplete: delete that folder, run `uv run course models` while "
            "you're online, then try again.") from None


def embed(texts):
    """Vectors for `texts` (a list of strings, or one string), as a numpy array of shape
    (len(texts), 384), each row normalised to length 1. No query instruction is added.

    Each text is embedded once per process: asking again for a text already seen is free, so
    checks may embed the whole corpus as often as they like."""
    try:
        import numpy as np  # comes with the retrieval group
    except ImportError:
        raise FriendlyFailure(INTEL_MAC_MESSAGE if intel_mac() else _not_installed()) from None

    if isinstance(texts, str):
        texts = [texts]
    texts = list(texts)
    if not all(isinstance(t, str) for t in texts):
        raise TypeError("embed() takes a list of strings")
    with _lock:
        missing = list(dict.fromkeys(t for t in texts if t not in _vectors))
        if missing:
            model = load_model()
            new = model.encode(missing, batch_size=32, normalize_embeddings=True,
                               convert_to_numpy=True, show_progress_bar=False)
            for text, row in zip(missing, np.asarray(new, dtype=np.float32)):
                row = row.copy()
                row.flags.writeable = False
                _vectors[text] = row
        if not texts:
            return np.zeros((0, DIMENSIONS), dtype=np.float32)
        return np.stack([_vectors[t] for t in texts])


def load_corpus(path: Path | None = None) -> list[dict]:
    """The frozen lessons in data/course-lessons.jsonl: dicts with slug, title, track and text."""
    path = path or CORPUS_FILE
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def folder_size(folder: Path) -> int:
    """Bytes in `folder`'s files (following the Hugging Face cache's links to its blobs)."""
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
