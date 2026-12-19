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

Modules 40-44 add three more: SmolLM2-135M, the small language model modules 41-43 train
(`load_smollm2()`, always in float32), faster-whisper's tiny Whisper model for speech-to-text
(`load_whisper()`) and a small text-to-speech voice (`load_tts()`); and MiniLM (the second
embedding model) also serves as module 43's classifier (`load_classifier(labels)`).

The models download once into the Hugging Face cache; `uv run course models` fetches the ones the
started modules need ahead of time (CI does, then grades with HF_HUB_OFFLINE=1). Nothing here
imports torch until a model is asked for, so modules that never embed anything never pay for it.

The frozen corpus that modules 31-36 search is data/course-lessons.jsonl (see data/README.md):
`load_corpus()` reads it. The fine-tuning dataset of modules 41-43 is
data/finetune-questions.jsonl: `load_finetune_questions()` reads it.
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
FINETUNE_FILE = COURSE_ROOT / "data" / "finetune-questions.jsonl"


@dataclass(frozen=True)
class ExtraFile:
    """A file a model needs that isn't in its Hub repo, pinned by its SHA-256 instead of a commit.
    It is kept in the Hugging Face cache folder ($HF_HOME/course-files/), so CI's cache of
    HF_HOME keeps it too."""

    name: str
    url: str
    sha256: str
    size: int


@dataclass(frozen=True)
class HubModel:
    """A model on the Hugging Face Hub, pinned to one commit, and the files the course reads."""

    name: str          # the course's short name, used in curriculum.toml's needs_models
    repo: str          # the Hub repo id
    revision: str      # the repo's commit (https://huggingface.co/api/models/<repo>, "sha")
    files: tuple[str, ...]
    about_mb: int      # the download, roughly, for messages
    what: str          # how messages describe it
    # The on-demand dependency group whose packages run it (see GROUPS): a module that needs the
    # model gets that group installed.
    group: str = "retrieval"
    extra: tuple[ExtraFile, ...] = ()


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

# Modules 41-43: SmolLM2-135M, the small language model learners train with LoRA. The revision the
# CPU spike used (branch spike/cpu-training; commit of 2025-02-06). Only the files a causal LM
# needs: the safetensors weights, the config, the generation config and the tokenizer files.
SMOLLM2 = "HuggingFaceTB/SmolLM2-135M"
SMOLLM2_REVISION = "93efa2f097d58c2a74874c7e644dbc9b0cee75a2"
SMOLLM2_FILES = ["config.json", "generation_config.json", "merges.txt", "model.safetensors",
                 "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json", "vocab.json"]

# Module 44: Whisper tiny for speech-to-text, converted for faster-whisper (CTranslate2), MIT.
# Commit of 2023-11-23. CTranslate2 reads model.bin, not safetensors.
WHISPER = "Systran/faster-whisper-tiny"
WHISPER_REVISION = "d90ca5fe260221311c53c58e660288d3deb8d356"
WHISPER_FILES = ["config.json", "model.bin", "tokenizer.json", "vocabulary.txt"]

# Module 44's optional task: a small English text-to-speech voice, Kitten TTS nano v0.2 (15M
# parameters, Apache-2.0), in sherpa-onnx's layout. Commit of 2025-08-20. sherpa-onnx 2 no longer
# bundles espeak-ng, so it turns English words into sounds with a pronunciation dictionary,
# lexicon-en-us.txt, which is published only as a sherpa-onnx release file: pinned here by its
# SHA-256 (the release's own digest for it; uploaded 2026-10-13). Words missing from it are
# skipped when spoken.
TTS = "csukuangfj/kitten-nano-en-v0_2-fp16"
TTS_REVISION = "7d14a97d38072576ddca7a673ab5bb49c43bb169"
TTS_FILES = ["LICENSE", "model.fp16.onnx", "tokens.txt", "voices.bin"]
TTS_LEXICON = ExtraFile(
    "lexicon-en-us.txt",
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/lexicon-en-us.txt",
    "8b67ae549a465eee78f92ecb74644ad90c3c58ce65f19c68baf85878a10ef73a", 6305773)

# Every model the course uses, by the short name curriculum.toml's needs_models lists. The order
# is fixed: CI's cache key lists the models in it, so a new model goes at the end.
MODELS: dict[str, HubModel] = {m.name: m for m in (
    HubModel("embedder", MODEL, REVISION, tuple(FILES), 130, "embedding model"),
    HubModel("reranker", RERANKER, RERANKER_REVISION, tuple(RERANKER_FILES), 92, "reranker"),
    HubModel("second-embedder", SECOND_MODEL, SECOND_REVISION, tuple(SECOND_FILES), 92,
             "second embedding model"),
    HubModel("smollm2", SMOLLM2, SMOLLM2_REVISION, tuple(SMOLLM2_FILES), 272,
             "small language model"),
    HubModel("whisper-tiny", WHISPER, WHISPER_REVISION, tuple(WHISPER_FILES), 78,
             "speech-to-text model (Whisper tiny)", group="multimodal"),
    HubModel("kitten-tts", TTS, TTS_REVISION, tuple(TTS_FILES), 31,
             "text-to-speech voice (Kitten TTS nano)", group="multimodal", extra=(TTS_LEXICON,)),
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
    if not all(_extra_ok(e) for e in m.extra):
        return None
    return Path(found[0]).parent


def extra_path(extra: ExtraFile) -> Path:
    """Where an ExtraFile is kept: $HF_HOME/course-files/<sha256>/<name>."""
    from huggingface_hub import constants

    return Path(constants.HF_HOME) / "course-files" / extra.sha256 / extra.name


def _extra_ok(extra: ExtraFile) -> bool:
    try:
        path = extra_path(extra)
    except ImportError:
        return False
    return path.is_file() and path.stat().st_size == extra.size


def _fetch_extra(extra: ExtraFile) -> None:
    """Download an ExtraFile and keep it only if its SHA-256 is the pinned one."""
    import urllib.request

    if _extra_ok(extra):
        return
    if _offline():
        raise OSError(f"{extra.name} isn't downloaded yet and HF_HUB_OFFLINE is set")
    path = extra_path(extra)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    digest = hashlib.sha256()
    with urllib.request.urlopen(extra.url, timeout=120) as response, part.open("wb") as out:
        while chunk := response.read(1 << 20):
            digest.update(chunk)
            out.write(chunk)
    if digest.hexdigest() != extra.sha256:
        part.unlink(missing_ok=True)
        raise OSError(f"{extra.url} changed: its SHA-256 isn't the pinned one, so it wasn't kept")
    part.replace(path)


def download(name: str = "embedder") -> Path:
    """Fetch a pinned model's files into the Hugging Face cache (only those not there yet), and
    return their folder. Fails kindly when it can't."""
    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        raise FriendlyFailure(_not_installed(hub_model(name).group)) from None
    m = hub_model(name)
    try:
        folder = Path(snapshot_download(m.repo, revision=m.revision, allow_patterns=list(m.files)))
        for extra in m.extra:
            _fetch_extra(extra)
        return folder
    except Exception as err:  # noqa: BLE001 - any failure here is "couldn't download"
        raise FriendlyFailure(_cant_download(err, m)) from None


def model_size(name: str) -> int:
    """Bytes a pinned model takes in the cache: the files the course reads, and any extra file
    (not the rest of its snapshot folder, which may hold files someone else downloaded)."""
    folder = cached_path(name)
    if folder is None:
        return 0
    m = hub_model(name)
    return (sum((folder / f).stat().st_size for f in m.files)
            + sum(extra_path(e).stat().st_size for e in m.extra))


# PyTorch and sentence-transformers live in the `retrieval` dependency group, which isn't
# installed by default (about 1 GB): `course start` installs it for a module that needs it.
INSTALL_COMMAND = "uv sync --group retrieval"


@dataclass(frozen=True)
class Group:
    """An on-demand dependency group (pyproject.toml's dependency-groups, not in default-groups):
    the packages whose presence shows it's installed, and how messages describe it."""

    name: str
    packages: tuple[str, ...]  # import names
    what: str                  # "PyTorch and sentence-transformers"
    size: str                  # the download and the space it takes, for the start message


# The groups `course start` installs on demand, in the order install commands name them. A
# module needs a group when curriculum.toml's needs_groups names it, or when one of its
# needs_models runs on it (HubModel.group).
GROUPS: dict[str, Group] = {g.name: g for g in (
    Group("retrieval", ("torch", "sentence_transformers", "peft"),
          "PyTorch and sentence-transformers", "about 300 MB to download and 1 GB on disk"),
    Group("multimodal", ("faster_whisper", "sherpa_onnx"), "faster-whisper and sherpa-onnx",
          "about 60 to 110 MB to download"),
)}


def install_command(groups) -> str:
    """The one `uv sync` that installs all these on-demand groups. They go in one command because
    `uv sync` removes any group it isn't asked for."""
    return "uv sync " + " ".join(f"--group {g}" for g in groups)


def missing_packages(name: str) -> list[str]:
    """The packages of an on-demand group that can't be imported (without importing any)."""
    import importlib.util

    importlib.invalidate_caches()
    return [p for p in GROUPS[name].packages if importlib.util.find_spec(p) is None]


def group_installed(name: str) -> bool:
    """Whether an on-demand group's packages can be imported (without importing them)."""
    if name == "retrieval":
        return retrieval_installed()
    import importlib.util

    importlib.invalidate_caches()
    return all(importlib.util.find_spec(p) is not None for p in GROUPS[name].packages)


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
    """Whether the `retrieval` group's packages can be imported (without importing them). peft
    counts too: a group installed before peft joined it (modules 41-43) is installed again."""
    import importlib.util

    importlib.invalidate_caches()
    return all(importlib.util.find_spec(name) is not None for name in GROUPS["retrieval"].packages)


def _not_installed(group: str = "retrieval") -> str:
    if group == "retrieval":
        return ("PyTorch and sentence-transformers aren't installed, so the embedding model can't "
                "run. (A plain `uv sync`, or rebuilding a Codespace, removes them.) In the course "
                f"folder, run `{INSTALL_COMMAND}`, then try again.")
    g = GROUPS[group]
    return (f"{g.what} aren't installed, so this model can't run. (A plain `uv sync`, or "
            "rebuilding a Codespace, removes them.) In the course folder, run "
            f"`uv sync --group retrieval --group {group}` (`uv sync` removes any group you don't "
            "name, and the earlier modules need `retrieval`), then try again.")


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


# ---------------------------------------------------------------------------------------------
# Modules 41-44: a language model to train, a classifier, speech-to-text and text-to-speech


def _folder(name: str) -> Path:
    """A pinned model's folder in the cache (downloaded first if it isn't there), after the checks
    every loader makes: not an Intel Mac, and the model's group installed."""
    if intel_mac():
        raise FriendlyFailure(INTEL_MAC_MESSAGE)
    m = hub_model(name)
    if not group_installed(m.group):
        raise FriendlyFailure(_not_installed(m.group))
    return cached_path(name) or download(name)


def _torch():
    """torch, with the thread count set and transformers' progress bars off."""
    import torch

    try:  # no "Loading weights" progress bar in a learner's check output
        from transformers.utils import logging as transformers_logging

        transformers_logging.disable_progress_bar()
    except ImportError:
        pass
    torch.set_num_threads(threads())
    return torch


def _broken(m: HubModel, folder: Path, err: Exception) -> FriendlyFailure:
    return FriendlyFailure(
        f"The {m.what} in {folder} wouldn't load ({type(err).__name__}: {err}). The download may "
        "be incomplete: delete that folder, run `uv run course models` while you're online, then "
        "try again.")


def load_smollm2():
    """SmolLM2-135M at its pinned revision, as `(tokenizer, model)`, on the CPU, in float32, with
    a pad token set (SmolLM2 has none: it pads with its end-of-text token, as the spike did).

    float32 on purpose: transformers 5 loads SmolLM2 in the bfloat16 its weights were saved in,
    and on CPUs without fast bfloat16 maths that trained 3.7 to 35 times slower in the spike.

    A fresh model every call (about a second), never a shared one: LoRA (peft's get_peft_model)
    changes the model it wraps, so a cached copy would carry one check's adapter into the next.
    Learners load the same thing with
    AutoModelForCausalLM.from_pretrained(SMOLLM2, revision=SMOLLM2_REVISION, dtype=torch.float32).
    """
    folder = _folder("smollm2")
    torch = _torch()
    from transformers import AutoModelForCausalLM, AutoTokenizer

    try:
        tokenizer = AutoTokenizer.from_pretrained(str(folder), local_files_only=True)
        model = AutoModelForCausalLM.from_pretrained(str(folder), dtype=torch.float32,
                                                     local_files_only=True)
    except Exception as err:  # noqa: BLE001 - a broken cache: say how to mend it
        raise _broken(MODELS["smollm2"], folder, err) from None
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model.generation_config.pad_token_id = tokenizer.pad_token_id
    return tokenizer, model


def load_classifier(labels):
    """Module 43's classifier: the second embedding model (all-MiniLM-L6-v2, at its pinned
    revision) with a new classification head of len(labels) outputs, as `(tokenizer, model)`, on
    the CPU, in float32. The labels are named (id2label, label2id), so predictions read as
    lesson slugs and transformers doesn't warn about num_labels.

    The head starts random (transformers says its weights are "newly initialized": that's expected,
    training fills them in), so call torch.manual_seed(...) first for repeatable runs. A fresh
    model every call. Learners write the same call:
    AutoModelForSequenceClassification.from_pretrained(SECOND_MODEL, revision=SECOND_REVISION,
    dtype=torch.float32, num_labels=len(labels), id2label=dict(enumerate(labels)),
    label2id={label: i for i, label in enumerate(labels)})."""
    labels = list(labels)
    if not labels or len(set(labels)) != len(labels):
        raise ValueError("load_classifier() takes a list of different label names")
    folder = _folder("second-embedder")
    torch = _torch()
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    try:
        tokenizer = AutoTokenizer.from_pretrained(str(folder), local_files_only=True)
        model = AutoModelForSequenceClassification.from_pretrained(
            str(folder), dtype=torch.float32, local_files_only=True, num_labels=len(labels),
            id2label=dict(enumerate(labels)), label2id={label: i for i, label in enumerate(labels)})
    except Exception as err:  # noqa: BLE001
        raise _broken(MODELS["second-embedder"], folder, err) from None
    return tokenizer, model


@lru_cache(maxsize=1)
def load_whisper():
    """faster-whisper's tiny Whisper model at its pinned revision, on the CPU with 8-bit weights
    (compute_type="int8"), loaded once per process. `segments, info = load_whisper().transcribe(
    "question.wav", language="en")`; each segment has `.text`. Learners write
    WhisperModel(WHISPER, revision=WHISPER_REVISION, device="cpu", compute_type="int8"): a bare
    WhisperModel("tiny") asks for the repo's newest commit, which isn't cached, and fails offline."""
    folder = _folder("whisper-tiny")
    from faster_whisper import WhisperModel

    try:
        return WhisperModel(str(folder), device="cpu", compute_type="int8", cpu_threads=threads())
    except Exception as err:  # noqa: BLE001
        raise _broken(MODELS["whisper-tiny"], folder, err) from None


@lru_cache(maxsize=1)
def load_tts():
    """The pinned Kitten TTS nano voice, as a sherpa_onnx.OfflineTts, on the CPU, loaded once per
    process. `audio = load_tts().generate("Hello!", sid=0, speed=1.0)` gives `audio.samples` (a
    list of floats) at `audio.sample_rate` (24,000 a second); `sherpa_onnx.write_wave(path,
    audio.samples, audio.sample_rate)` saves a WAV file. Words its dictionary lacks are skipped."""
    folder = _folder("kitten-tts")
    import sherpa_onnx

    try:
        kitten = sherpa_onnx.OfflineTtsKittenModelConfig(
            model=str(folder / "model.fp16.onnx"), voices=str(folder / "voices.bin"),
            tokens=str(folder / "tokens.txt"), lexicon=str(extra_path(TTS_LEXICON)))
        config = sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(
            kitten=kitten, num_threads=threads(), provider="cpu"))
        if not config.validate():
            raise ValueError("sherpa-onnx says the voice's files are incomplete")
        return sherpa_onnx.OfflineTts(config)
    except Exception as err:  # noqa: BLE001
        raise _broken(MODELS["kitten-tts"], folder, err) from None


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


SPLITS = ("train", "held_out")


def load_finetune_questions(split: str | None = None, path: Path | None = None) -> list[dict]:
    """The frozen fine-tuning dataset, data/finetune-questions.jsonl (modules 41-43): dicts with
    id, question, lesson, answer and split, in file order. `split` keeps only "train" or
    "held_out" rows."""
    if split is not None and split not in SPLITS:
        raise ValueError(f"split is 'train', 'held_out' or None, not {split!r}")
    path = path or FINETUNE_FILE
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]
    return [r for r in rows if split is None or r["split"] == split]


def finetune_labels(rows: list[dict] | None = None) -> list[str]:
    """The dataset's labels (lesson slugs), sorted: label i of a classifier is finetune_labels()[i]."""
    return sorted({r["lesson"] for r in (rows if rows is not None else load_finetune_questions())})


def folder_size(folder: Path) -> int:
    """Bytes in `folder`'s files (following the Hugging Face cache's links to its blobs)."""
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
