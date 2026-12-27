"""course.embeddings (the pinned embedding model), the frozen corpus, `course models`, and the CI
steps that cache the model.

The model is real (BAAI/bge-small-en-v1.5 at a pinned revision): these tests need it in the
Hugging Face cache, as CI's platform workflow puts it there (`uv run course models`).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import numpy as np
import pytest
import yaml

from course import embeddings
from course.testing import FriendlyFailure

ROOT = Path(__file__).resolve().parents[1]


def run_course(*args: str, env: dict | None = None, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    full = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "NO_COLOR": "1", **(env or {})}
    return subprocess.run([sys.executable, "-m", "course", *args], cwd=cwd, env=full,
                          capture_output=True, text=True, timeout=300)


# ---------------------------------------------------------------------------------------------
# The model


def test_the_model_is_pinned():
    assert embeddings.MODEL == "BAAI/bge-small-en-v1.5"
    assert re.fullmatch(r"[0-9a-f]{40}", embeddings.REVISION)
    assert embeddings.DIMENSIONS == 384


def test_embed_gives_normalised_vectors_that_rank_by_meaning():
    texts = ["How do I undo my last commit?",
             "git revert makes a new commit that undoes an earlier one",
             "A dictionary maps keys to values"]
    v = embeddings.embed(texts)
    assert v.shape == (3, 384) and v.dtype == np.float32
    assert np.allclose(np.linalg.norm(v, axis=1), 1, atol=1e-4)
    scores = v[1:] @ v[0]
    assert scores[0] > scores[1] + 0.2, scores  # rankings and margins, never exact floats
    assert embeddings.embed("A dictionary maps keys to values").shape == (1, 384)
    assert embeddings.embed([]).shape == (0, 384)
    with pytest.raises(TypeError):
        embeddings.embed([1, 2])


def test_embed_works_out_each_text_once(monkeypatch):
    calls = []

    class Model:
        def encode(self, texts, **kwargs):
            calls.append(list(texts))
            assert kwargs["normalize_embeddings"] is True
            return np.ones((len(texts), 384), dtype=np.float32) / np.sqrt(384)

    monkeypatch.setattr(embeddings, "load_model", lambda: Model())
    monkeypatch.setattr(embeddings, "_vectors", {})
    first = embeddings.embed(["a", "b", "a"])
    again = embeddings.embed(["b", "c"])
    assert calls == [["a", "b"], ["c"]]  # "b" was already known, and "a" twice is one text
    assert first.shape == (3, 384) and again.shape == (2, 384)
    with pytest.raises(ValueError):  # the cached rows are read-only: a caller can't spoil them
        embeddings._vectors["a"][0] = 5.0


def test_threads(monkeypatch):
    monkeypatch.setenv(embeddings.THREADS_VARIABLE, "3")
    assert embeddings.threads() == 3
    monkeypatch.setenv(embeddings.THREADS_VARIABLE, "lots")
    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    assert embeddings.threads() == 2
    monkeypatch.setattr(os, "cpu_count", lambda: 2)
    assert embeddings.threads() == 1


def test_no_model_and_offline_fails_kindly(tmp_path):
    """With an empty cache and HF_HUB_OFFLINE=1, a check gets a FriendlyFailure that names the fix."""
    code = ("from course.embeddings import embed\n"
            "from course.testing import FriendlyFailure\n"
            "try:\n    embed(['hello'])\n"
            "except FriendlyFailure as err:\n    print('FRIENDLY', err.friendly)\n")
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "HF_HOME": str(tmp_path / "hf"),
           "HF_HUB_OFFLINE": "1"}
    r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True,
                       timeout=300)
    assert "FRIENDLY" in r.stdout, r.stdout + r.stderr
    assert "uv run course models" in r.stdout and "HF_HUB_OFFLINE" in r.stdout


def test_importing_the_course_never_imports_torch():
    """Modules 25-30 must not pay for PyTorch: only asking for a vector loads it."""
    code = ("import sys\nimport course.cli, course.fake_llm, course.live, course.testing, "
            "course.embeddings\nprint('torch' in sys.modules, 'sentence_transformers' in sys.modules)")
    r = subprocess.run([sys.executable, "-c", code], env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
                       capture_output=True, text=True, timeout=120)
    assert r.stdout.split() == ["False", "False"], r.stdout + r.stderr


# ---------------------------------------------------------------------------------------------
# `uv run course models`


def test_course_models_is_idempotent():
    embeddings.load_model()  # the model is in the cache (CI downloads it first)
    r = run_course("models")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "already here" in r.stdout and embeddings.REVISION in r.stdout and "MB" in r.stdout


def test_course_models_offline_with_nothing_cached_says_what_to_do(tmp_path):
    r = run_course("models", env={"HF_HOME": str(tmp_path / "hf"), "HF_HUB_OFFLINE": "1"})
    assert r.returncode == 1
    assert "HF_HUB_OFFLINE" in r.stderr and "uv run course models" in r.stderr
    assert "Traceback" not in r.stderr


def tiny_course(root: Path, started: list[str]) -> Path:
    (root / "curriculum.toml").write_text(
        '[[module]]\nslug = "git-commits"\ntitle = "Commits"\n\n'
        '[[module]]\nslug = "llm-embeddings"\ntitle = "Embeddings"\nneeds_models = true\n'
        'live_needs = ["LLM_EMBED_MODEL"]\n')
    for slug in started:
        (root / "work" / slug).mkdir(parents=True)
    return root


BGE_KEY = f"BAAI--bge-small-en-v1.5-{embeddings.REVISION}"
RERANKER_KEY = f"cross-encoder--ms-marco-MiniLM-L6-v2-{embeddings.RERANKER_REVISION}"
SECOND_KEY = f"sentence-transformers--all-MiniLM-L6-v2-{embeddings.SECOND_REVISION}"


def tuning_course(root: Path, started: list[str]) -> Path:
    """tiny_course plus a module that lists its models, as module 35 will."""
    tiny_course(root, started)
    with (root / "curriculum.toml").open("a") as f:
        f.write('\n[[module]]\nslug = "llm-retrieval-tuning"\ntitle = "Tuning"\n'
                'needs_models = ["reranker", "embedder"]\n')
    return root


SMOLLM2_KEY = f"HuggingFaceTB--SmolLM2-135M-{embeddings.SMOLLM2_REVISION}"
WHISPER_KEY = f"Systran--faster-whisper-tiny-{embeddings.WHISPER_REVISION}"
TTS_KEY = f"csukuangfj--kitten-nano-en-v0_2-fp16-{embeddings.TTS_REVISION}"


def training_course(root: Path, started: list[str]) -> Path:
    """tuning_course plus modules shaped like 41 (PyTorch, no model), 43 and 44."""
    tuning_course(root, started)
    with (root / "curriculum.toml").open("a") as f:
        f.write('\n[[module]]\nslug = "llm-training-basics"\ntitle = "Training"\n'
                'needs_groups = ["retrieval"]\n'
                '\n[[module]]\nslug = "llm-finetune"\ntitle = "Fine-tune"\n'
                'needs_models = ["smollm2", "second-embedder"]\n'
                '\n[[module]]\nslug = "llm-multimodal"\ntitle = "Multimodal"\n'
                'needs_models = ["whisper-tiny", "kitten-tts"]\n')
    return root


@pytest.mark.parametrize("started, needed, models, key, groups", [
    ([], "false", "", f"hf-{BGE_KEY}", ""),
    (["git-commits"], "false", "", f"hf-{BGE_KEY}", ""),
    (["git-commits", "llm-embeddings"], "true", "embedder", f"hf-{BGE_KEY}",  # the key CI always had
     "--group retrieval"),
    (["llm-retrieval-tuning"], "true", "embedder,reranker", f"hf-{BGE_KEY}_{RERANKER_KEY}",
     "--group retrieval"),
    (["llm-training-basics"], "false", "", f"hf-{BGE_KEY}", "--group retrieval"),  # PyTorch, no model
    (["llm-finetune"], "true", "second-embedder,smollm2", f"hf-{SECOND_KEY}_{SMOLLM2_KEY}",
     "--group retrieval"),
    (["llm-multimodal"], "true", "whisper-tiny,kitten-tts", f"hf-{WHISPER_KEY}_{TTS_KEY}",
     "--group multimodal"),
    (["llm-multimodal", "llm-embeddings"], "true", "embedder,whisper-tiny,kitten-tts",
     f"hf-{BGE_KEY}_{WHISPER_KEY}_{TTS_KEY}", "--group retrieval --group multimodal"),
])
def test_course_models_needed_reads_needs_models(tmp_path, started, needed, models, key, groups):
    root = training_course(tmp_path, started)
    r = run_course("models", "--needed", "--course-root", str(root), "--work-root", str(root),
                   cwd=root)
    assert r.returncode == 0, r.stderr
    lines = dict(line.split("=", 1) for line in r.stdout.splitlines())
    assert lines == {"needed": needed, "models": models, "cache-key": key, "groups": groups}


def test_course_models_all_needed_covers_every_model(tmp_path):
    root = tuning_course(tmp_path, [])
    r = run_course("models", "--all", "--needed", "--course-root", str(root), "--work-root",
                   str(root), cwd=root)
    lines = dict(line.split("=", 1) for line in r.stdout.splitlines())
    assert lines["models"] == "embedder,reranker,second-embedder,smollm2,whisper-tiny,kitten-tts"
    # New models go at the end, so the older keys' prefix is unchanged.
    assert lines["cache-key"] == (f"hf-{BGE_KEY}_{RERANKER_KEY}_{SECOND_KEY}_{SMOLLM2_KEY}_"
                                  f"{WHISPER_KEY}_{TTS_KEY}")
    assert len(lines["cache-key"]) <= 512  # actions/cache's limit
    assert lines["groups"] == "--group retrieval --group multimodal"


def test_a_cache_key_past_the_limit_becomes_a_digest(monkeypatch):
    from course import cli

    monkeypatch.setitem(embeddings.MODELS, "huge", embeddings.HubModel(
        "huge", "x/" + "y" * 600, "0" * 40, ["model.safetensors"], 1, "huge model"))
    key = cli.models_cache_key(["embedder", "huge"])
    assert re.fullmatch(r"hf-sha256-[0-9a-f]{64}", key)
    assert key == cli.models_cache_key(["embedder", "huge"])
    assert cli.models_cache_key(["embedder"]) == f"hf-{BGE_KEY}"


def test_needs_groups_and_models_make_a_modules_groups(tmp_path):
    from course import cli
    from course.config import load_curriculum

    modules = {m.slug: m for m in load_curriculum(training_course(tmp_path, []))}
    assert modules["llm-training-basics"].groups == ("retrieval",)
    assert modules["llm-training-basics"].models == () and not modules["llm-training-basics"].needs_models
    assert modules["git-commits"].groups == ()
    assert cli.module_groups(modules["git-commits"]) == []
    assert cli.module_groups(modules["llm-embeddings"]) == ["retrieval"]
    assert cli.module_groups(modules["llm-training-basics"]) == ["retrieval"]
    assert cli.module_groups(modules["llm-finetune"]) == ["retrieval"]
    assert cli.module_groups(modules["llm-multimodal"]) == ["multimodal"]


@pytest.mark.parametrize("value", ['"retrieval"', "[1]", '[""]', "true"])
def test_a_bad_needs_groups_is_a_clear_error(tmp_path, value):
    from course.config import load_curriculum

    (tmp_path / "curriculum.toml").write_text(
        f'[[module]]\nslug = "x"\ntitle = "X"\nneeds_groups = {value}\n')
    with pytest.raises(ValueError, match="needs_groups is a list"):
        load_curriculum(tmp_path)


def test_every_group_named_in_the_curriculum_exists():
    from course.config import load_curriculum

    for module in load_curriculum(ROOT):
        for name in module.groups:
            assert name in embeddings.GROUPS, (module.slug, name)


def test_curriculum_fields_for_the_retrieval_modules(tmp_path):
    from course.config import load_curriculum

    modules = {m.slug: m for m in load_curriculum(tuning_course(tmp_path, []))}
    assert modules["llm-embeddings"].needs_models is True
    assert modules["llm-embeddings"].models == ("embedder",)
    assert modules["llm-embeddings"].live_needs == ("LLM_EMBED_MODEL",)
    assert modules["git-commits"].needs_models is False and modules["git-commits"].live_needs == ()
    assert modules["git-commits"].models == ()
    assert modules["llm-retrieval-tuning"].needs_models is True
    assert modules["llm-retrieval-tuning"].models == ("reranker", "embedder")


@pytest.mark.parametrize("value", ['"yes"', "[1]", '[""]'])
def test_a_bad_needs_models_is_a_clear_error(tmp_path, value):
    from course.config import load_curriculum

    (tmp_path / "curriculum.toml").write_text(
        f'[[module]]\nslug = "x"\ntitle = "X"\nneeds_models = {value}\n')
    with pytest.raises(ValueError, match="needs_models is true, false or a list"):
        load_curriculum(tmp_path)


def test_every_model_named_in_the_curriculum_exists():
    from course.config import load_curriculum

    for module in load_curriculum(ROOT):
        for name in module.models:
            assert name in embeddings.MODELS, (module.slug, name)


def test_an_unknown_model_name_is_refused(tmp_path):
    (tmp_path / "curriculum.toml").write_text(
        '[[module]]\nslug = "x"\ntitle = "X"\nneeds_models = ["reranker", "rerankr"]\n')
    (tmp_path / "work" / "x").mkdir(parents=True)
    r = run_course("models", "--needed", "--course-root", str(tmp_path), "--work-root",
                   str(tmp_path), cwd=tmp_path)
    assert r.returncode == 1 and "rerankr" in r.stderr and "second-embedder" in r.stderr


# ---------------------------------------------------------------------------------------------
# Module 35's models: the reranker and the second embedding model


def test_the_new_models_are_pinned():
    assert embeddings.RERANKER == "cross-encoder/ms-marco-MiniLM-L6-v2"
    assert embeddings.SECOND_MODEL == "sentence-transformers/all-MiniLM-L6-v2"
    for name, m in embeddings.MODELS.items():
        assert re.fullmatch(r"[0-9a-f]{40}", m.revision), name
        assert m.group in embeddings.GROUPS, name
        if m.group == "retrieval":  # transformers models: safetensors, never pickled weights
            assert "model.safetensors" in m.files and "pytorch_model.bin" not in m.files
    # The order is fixed (CI's cache key lists them in it): new models go at the end.
    assert list(embeddings.MODELS) == ["embedder", "reranker", "second-embedder", "smollm2",
                                       "whisper-tiny", "kitten-tts"]
    assert embeddings.hub_model(embeddings.RERANKER).name == "reranker"
    with pytest.raises(ValueError, match="No course model"):
        embeddings.hub_model("gpt")


def test_course_models_all_is_idempotent():
    """CI's platform workflow fetches every model (course models --all); a second run fetches
    nothing, offline."""
    r = run_course("models", "--all", env={"HF_HUB_OFFLINE": "1"})
    assert r.returncode == 0, r.stdout + r.stderr
    for m in embeddings.MODELS.values():
        assert f"{m.repo} is already here" in r.stdout and m.revision in r.stdout


LOAD_OFFLINE = """
import numpy as np
from sentence_transformers import CrossEncoder, SentenceTransformer
from course import embeddings as e

# The course's loaders, from the cache only.
reranker = e.load_reranker()
scores = reranker.predict([
    ("How do I get back a commit I reset away?", "git reflog lists every commit HEAD pointed to, so you can find a lost commit."),
    ("How do I get back a commit I reset away?", "A dictionary maps keys to values.")])
second = e.embed(["How do I undo a commit?", "git revert undoes a commit", "A dict maps keys"],
                 model=e.SECOND_MODEL)
bge = e.embed(["How do I undo a commit?"])
# As a learner loads them: by name and revision.
again = CrossEncoder(e.RERANKER, revision=e.RERANKER_REVISION, device="cpu")
own = SentenceTransformer(e.SECOND_MODEL, revision=e.SECOND_REVISION, device="cpu")
print("RERANKER", type(reranker).__name__, scores[0] > scores[1] + 2,
      abs(float(again.predict([("a", "b")])[0]) - float(reranker.predict([("a", "b")])[0])) < 1e-3)
print("SECOND", second.shape, second.dtype, bool(np.allclose(np.linalg.norm(second, axis=1), 1, atol=1e-4)),
      float(second[1] @ second[0]) > float(second[2] @ second[0]) + 0.2,
      bool(np.allclose(own.encode(["A dict maps keys"], normalize_embeddings=True)[0], second[2], atol=1e-4)),
      float(second[0] @ bge[0]) < 0.99)
"""


def test_the_reranker_and_second_model_load_offline_at_their_revisions():
    """Both load from the Hugging Face cache with HF_HUB_OFFLINE=1, through the course's loaders
    and as a learner writes it (repo id and revision), and behave: the reranker puts the answer
    first; the second model gives normalised 384-number vectors that rank by meaning."""
    r = subprocess.run([sys.executable, "-c", LOAD_OFFLINE], capture_output=True, text=True,
                       timeout=300, env={**os.environ, "PYTHONPATH": str(ROOT / "src"),
                                         "HF_HUB_OFFLINE": "1"})
    out = dict(line.split(" ", 1) for line in r.stdout.splitlines() if line.startswith(("RERANKER", "SECOND")))
    assert out.get("RERANKER") == "CrossEncoder True True", r.stdout + r.stderr
    assert out.get("SECOND") == "(3, 384) float32 True True True True", r.stdout + r.stderr


# ---------------------------------------------------------------------------------------------
# Modules 41-44's models: SmolLM2, the classifier on MiniLM, Whisper tiny and the Kitten voice


LOAD_TRAINING = """
import torch
from transformers import AutoModelForCausalLM
from course import embeddings as e

tok, model = e.load_smollm2()
ids = tok(["The capital of France is", "Hi"], return_tensors="pt", padding=True)
# As a learner loads it: by name and revision, in float32 (transformers 5 picks bfloat16).
own = AutoModelForCausalLM.from_pretrained(e.SMOLLM2, revision=e.SMOLLM2_REVISION,
                                           dtype=torch.float32)
with torch.no_grad():
    same = torch.allclose(model(**ids).logits, own(**ids).logits, atol=1e-4)
print("SMOLLM2", {str(p.dtype) for p in model.parameters()} == {"torch.float32"},
      tok.pad_token == tok.eos_token, model.generation_config.pad_token_id == tok.pad_token_id,
      model.num_parameters() // 1_000_000, same)
labels = e.finetune_labels()
ctok, clf = e.load_classifier(labels)
with torch.no_grad():
    logits = clf(**ctok(["How do I undo a commit?"], return_tensors="pt")).logits
print("CLASSIFIER", clf.num_labels, clf.config.id2label[0] == labels[0],
      clf.config.label2id[labels[-1]] == 7, tuple(logits.shape),
      {str(p.dtype) for p in clf.parameters()} == {"torch.float32"})
"""


def test_smollm2_and_the_classifier_load_offline_in_float32():
    """SmolLM2 loads from the cache with HF_HUB_OFFLINE=1 in float32 with a pad token, the same
    as a learner's from_pretrained(repo, revision=..., dtype=torch.float32); the classifier is
    MiniLM with the dataset's eight labels named."""
    r = subprocess.run([sys.executable, "-c", LOAD_TRAINING], capture_output=True, text=True,
                       timeout=300, env={**os.environ, "PYTHONPATH": str(ROOT / "src"),
                                         "HF_HUB_OFFLINE": "1", "OMP_NUM_THREADS": "2"})
    out = dict(line.split(" ", 1) for line in r.stdout.splitlines()
               if line.startswith(("SMOLLM2", "CLASSIFIER")))
    assert out.get("SMOLLM2") == "True True True 134 True", r.stdout + r.stderr
    assert out.get("CLASSIFIER") == "8 True True (1, 8) True", r.stdout + r.stderr


def test_the_classifier_needs_distinct_labels():
    for labels in ([], ["a", "a"]):
        with pytest.raises(ValueError):
            embeddings.load_classifier(labels)


SPEECH_ROUND_TRIP = """
import sherpa_onnx
from course import embeddings as e

tts = e.load_tts()
audio = tts.generate("Use a dictionary to count words.", sid=0, speed=1.0)
sherpa_onnx.write_wave(PATH, audio.samples, audio.sample_rate)
segments, info = e.load_whisper().transcribe(PATH, language="en")
print("SPEECH", audio.sample_rate, len(audio.samples) > audio.sample_rate,
      " ".join(s.text.strip() for s in segments).lower())
# As a learner loads it: by repo id and revision (a bare "tiny" finds no cached snapshot offline).
from faster_whisper import WhisperModel
own = WhisperModel(e.WHISPER, revision=e.WHISPER_REVISION, device="cpu", compute_type="int8")
print("LEARNER", " ".join(s.text.strip() for s in own.transcribe(PATH, language="en")[0]).lower())
"""


def test_the_voice_and_whisper_load_offline_and_understand_each_other(tmp_path):
    """The Kitten voice says a sentence (with its pinned lexicon, no espeak-ng) and Whisper tiny
    writes it back, both from the cache with HF_HUB_OFFLINE=1, on the CPU."""
    code = f"PATH = {str(tmp_path / 'said.wav')!r}\n" + SPEECH_ROUND_TRIP
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300,
                       env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "HF_HUB_OFFLINE": "1",
                            "OMP_NUM_THREADS": "2"})
    line = next((ln for ln in r.stdout.splitlines() if ln.startswith("SPEECH")), "")
    assert line.startswith("SPEECH 24000 True "), r.stdout + r.stderr
    assert "dictionary" in line and "count" in line, line
    assert f"LEARNER {line.split(' ', 3)[3]}" in r.stdout, r.stdout + r.stderr


def test_the_lexicon_is_pinned_by_its_hash():
    lexicon = embeddings.TTS_LEXICON
    assert lexicon.url.startswith("https://github.com/k2-fsa/sherpa-onnx/releases/download/")
    assert re.fullmatch(r"[0-9a-f]{64}", lexicon.sha256)
    path = embeddings.extra_path(lexicon)
    assert path.parent.name == lexicon.sha256 and path.name == "lexicon-en-us.txt"
    if path.is_file():  # CI's platform workflow downloads it with the models
        import hashlib

        assert hashlib.sha256(path.read_bytes()).hexdigest() == lexicon.sha256


# ---------------------------------------------------------------------------------------------
# embed_cached(): vectors kept on disk


class CountingModel:
    def __init__(self):
        self.calls = []

    def encode(self, texts, **kwargs):
        self.calls.append(list(texts))
        rng = np.random.default_rng(len(texts))
        rows = rng.normal(size=(len(texts), 384)).astype(np.float32)
        return rows / np.linalg.norm(rows, axis=1, keepdims=True)


def test_embed_cached_embeds_only_texts_it_has_never_seen(tmp_path, monkeypatch):
    model = CountingModel()
    monkeypatch.setattr(embeddings, "load_model", lambda: model)
    monkeypatch.setattr(embeddings, "_vectors", {})
    first = embeddings.embed_cached(["a", "b", "a"], folder=tmp_path)
    assert model.calls == [["a", "b"]] and first.shape == (3, 384) and first.dtype == np.float32
    assert np.array_equal(first[0], first[2])
    monkeypatch.setattr(embeddings, "_vectors", {})  # a new process: only the disk remembers
    second = embeddings.embed_cached(["b", "c"], folder=tmp_path)
    assert model.calls == [["a", "b"], ["c"]]  # "b" came from disk
    assert np.array_equal(second[0], first[1])
    second[0, 0] = 9.0  # the caller's copy: changing it spoils nothing
    assert embeddings.embed_cached(["b"], folder=tmp_path)[0, 0] != 9.0
    files = list(tmp_path.iterdir())
    assert [f.name for f in files] == [f"BAAI--bge-small-en-v1.5@{embeddings.REVISION}.sqlite"]
    assert embeddings.embed_cached([], folder=tmp_path).shape == (0, 384)


def test_embed_cached_keeps_each_model_apart_and_reads_the_environment(tmp_path, monkeypatch):
    bge, second = CountingModel(), CountingModel()
    monkeypatch.setattr(embeddings, "load_model", lambda: bge)
    monkeypatch.setattr(embeddings, "load_second_model", lambda: second)
    monkeypatch.setattr(embeddings, "_vectors", {})
    monkeypatch.setattr(embeddings, "_other_vectors", {})
    monkeypatch.setenv(embeddings.CACHE_VARIABLE, str(tmp_path / "here"))
    embeddings.embed_cached(["a"])
    embeddings.embed_cached(["a"], model=embeddings.SECOND_MODEL)
    embeddings.embed_cached(["a"], model="second-embedder")
    assert bge.calls == [["a"]] and second.calls == [["a"]]
    assert len(list((tmp_path / "here").glob("*.sqlite"))) == 2
    with pytest.raises(ValueError, match="isn't an embedding model"):
        embeddings.embed_cached(["a"], model=embeddings.RERANKER)


def test_embed_cached_gives_the_same_vectors_as_embed(tmp_path):
    texts = ["How do I undo my last commit?", "A dictionary maps keys to values"]
    direct = embeddings.embed(texts)
    embeddings.embed_cached(texts, folder=tmp_path)
    from_disk = embeddings.embed_cached(texts, folder=tmp_path)
    assert from_disk.shape == (2, 384) and from_disk.dtype == np.float32
    assert np.allclose(from_disk, direct, atol=1e-5)
    assert embeddings.cache_folder().parts[-2:] == (".cache", "course-embeddings")
    assert ".cache/" in (ROOT / ".gitignore").read_text().splitlines()


# ---------------------------------------------------------------------------------------------
# CI: both workflows cache the model and grade offline


@pytest.mark.parametrize("name, grade", [("check.yml", "course ci"), ("platform.yml", "pytest")])
def test_workflows_cache_the_model_and_grade_offline(name, grade):
    flow = yaml.safe_load((ROOT / ".github" / "workflows" / name).read_text())
    assert flow["env"]["HF_HOME"]
    steps = flow["jobs"]["test" if name == "platform.yml" else "check"]["steps"]
    runs = [s.get("run", "") for s in steps]
    # The platform's own tests need every model, however few modules are started there (--all).
    extra = " --all" if name == "platform.yml" else ""
    needed = next(i for i, r in enumerate(runs) if f"course models{extra} --needed" in r)
    cache = next(i for i, s in enumerate(steps) if str(s.get("uses", "")).startswith("actions/cache"))
    fetch = next(i for i, r in enumerate(runs) if re.search(rf"course models{extra}\s*$", r.strip()))
    graded = next(i for i, r in enumerate(runs) if grade in r)
    assert needed < cache < fetch < graded
    assert steps[cache]["with"] == {"path": "${{ env.HF_HOME }}",
                                    "key": "${{ steps.models.outputs.cache-key }}"}
    assert steps[graded]["env"]["HF_HUB_OFFLINE"] == "1"


def test_learners_ci_installs_pytorch_only_when_a_started_module_needs_it():
    """Git-only learners' CI stays as fast as before: the on-demand groups wait for --needed,
    and come in one `uv sync` with every group the started modules need."""
    steps = yaml.safe_load((ROOT / ".github/workflows/check.yml").read_text())["jobs"]["check"]["steps"]
    assert next(s for s in steps if s.get("name") == "Install")["run"].strip() == "uv sync --frozen"
    rest = [s for s in steps if "uv sync" in s.get("run", "") and s.get("name") != "Install"]
    assert len(rest) == 1
    assert rest[0]["run"].strip() == "uv sync --frozen ${{ steps.models.outputs.groups }}"
    assert rest[0]["if"] == "steps.models.outputs.groups != ''"
    assert rest[0]["env"]["UV_HTTP_TIMEOUT"] == "300"
    for s in steps:
        if "uv run" in s.get("run", ""):
            assert "uv run --no-sync" in s["run"], s["run"]
    for s in steps:
        if "models" in s.get("name", "").lower() and s.get("id") != "models":
            assert s["if"] == "steps.models.outputs.needed == 'true'", s
    platform = yaml.safe_load((ROOT / ".github/workflows/platform.yml").read_text())["jobs"]["test"]["steps"]
    assert any(s.get("run", "").startswith("uv sync --frozen --all-groups") for s in platform)


def test_the_retrieval_group_is_installed_only_on_demand_and_never_on_intel_macs():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    groups = project["dependency-groups"]
    defaults = project["tool"]["uv"]["default-groups"]
    on_demand = {"retrieval", "multimodal"}
    assert on_demand == set(embeddings.GROUPS)
    assert not on_demand & set(defaults) and sorted(defaults) == sorted(set(groups) - on_demand)
    names = {re.match(r"[\w-]+", d).group(0): d for d in groups["retrieval"]}
    assert set(names) == {"torch", "sentence-transformers", "peft"}
    multimodal = {re.match(r"[\w-]+", d).group(0): d for d in groups["multimodal"]}
    assert set(multimodal) == {"faster-whisper", "sherpa-onnx", "av"}
    # faster-whisper 1.2.1 calls av.open(metadata_errors=...), which av 19 removed.
    assert "<19" in multimodal["av"]
    for spec in [*names.values(), *multimodal.values()]:
        assert spec.endswith("; sys_platform != 'darwin' or platform_machine != 'x86_64'"), spec
    assert {"psycopg[binary]", "pgvector"} <= {re.match(r"[\w\[\]-]+", d).group(0) for d in groups["llm"]}
    lock = (ROOT / "uv.lock").read_text()
    assert "torch-2" in lock and "manylinux_2_28_x86_64" in lock and "win_amd64" in lock


# ---------------------------------------------------------------------------------------------
# Installing the retrieval group when a module needs it, and refusing on Intel Macs


@pytest.fixture
def retrieval_course(tmp_path, monkeypatch):
    """A tiny course with a needs_models module, and a fake `uv` so nothing is downloaded."""
    from course import cli

    root = tmp_path / "course"
    (root / "modules" / "llm-embeddings").mkdir(parents=True)
    (root / "modules" / "git-commits").mkdir(parents=True)
    (root / "modules" / "llm-rag").mkdir(parents=True)
    tiny_course(root, [])
    with (root / "curriculum.toml").open("a") as f:
        f.write('\n[[module]]\nslug = "llm-rag"\ntitle = "RAG"\nneeds_models = true\n')
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("UV_HTTP_TIMEOUT", raising=False)
    monkeypatch.setattr(embeddings, "intel_mac", lambda: False)
    state = {"installed": False, "runs": []}
    monkeypatch.setattr(embeddings, "retrieval_installed", lambda: state["installed"])
    monkeypatch.setattr(cli.shutil, "which", lambda name: "/usr/bin/uv" if name == "uv" else None)

    def fake_run(cmd, **kwargs):
        if cmd[:2] == ["/usr/bin/uv", "sync"]:
            state["runs"].append((cmd, kwargs.get("cwd")))
            state["timeout"] = (kwargs.get("env") or {}).get("UV_HTTP_TIMEOUT")
            state["installed"] = state.get("works", True)
            return subprocess.CompletedProcess(cmd, 0 if state["installed"] else 2)
        return real_run(cmd, **kwargs)

    real_run = subprocess.run
    monkeypatch.setattr(cli.subprocess, "run", fake_run)

    def course(*args):
        return cli.main([*args, "--course-root", str(root), "--work-root", str(root)])

    return root, state, course


def test_start_installs_the_retrieval_group_first(retrieval_course, capsys):
    root, state, course = retrieval_course
    assert course("start", "llm-embeddings") == 0
    out = capsys.readouterr().out
    assert "installing PyTorch (CPU-only) and sentence-transformers" in out and "1 GB" in out
    assert "$ uv sync --group retrieval" in out and "Started" in out
    assert state["runs"] == [(["/usr/bin/uv", "sync", "--group", "retrieval"], root)]
    assert state["timeout"] == "300"  # PyTorch's wheel outlasts uv's 30-second default
    assert (root / "work" / "llm-embeddings").is_dir()
    assert course("start", "llm-embeddings") == 0 and len(state["runs"]) == 1  # already there


def test_a_learners_own_uv_timeout_wins(retrieval_course, monkeypatch):
    root, state, course = retrieval_course
    monkeypatch.setenv("UV_HTTP_TIMEOUT", "900")
    assert course("start", "llm-embeddings") == 0 and state["timeout"] == "900"


def test_start_of_other_modules_installs_nothing(retrieval_course):
    root, state, course = retrieval_course
    assert course("start", "git-commits") == 0 and state["runs"] == []


def test_a_failed_install_says_what_to_run_and_doesnt_start(retrieval_course, capsys):
    root, state, course = retrieval_course
    state["works"] = False
    assert course("start", "llm-embeddings") == 1
    assert "run `uv sync --group retrieval` yourself" in capsys.readouterr().err
    assert not (root / "work" / "llm-embeddings").exists()


def test_check_puts_a_removed_group_back_once(retrieval_course, capsys):
    root, state, course = retrieval_course
    (root / "work" / "llm-embeddings").mkdir(parents=True)
    (root / "work" / "llm-rag").mkdir(parents=True)
    course("check")
    out = capsys.readouterr().out
    assert out.count("a plain `uv sync`, or rebuilding a Codespace, removes them") == 1
    assert len(state["runs"]) == 1  # one install for both modules
    course("check")  # installed now: nothing more to do
    assert len(state["runs"]) == 1


def test_a_failed_install_during_check_is_tried_once(retrieval_course, capsys):
    root, state, course = retrieval_course
    state["works"] = False
    (root / "work" / "llm-embeddings").mkdir(parents=True)
    (root / "work" / "llm-rag").mkdir(parents=True)
    course("check")
    assert len(state["runs"]) == 1
    assert capsys.readouterr().err.count("run `uv sync --group retrieval` yourself") == 1


def test_in_ci_it_only_says_what_to_run(retrieval_course, monkeypatch, capsys):
    root, state, course = retrieval_course
    monkeypatch.setenv("CI", "true")
    (root / "work" / "llm-embeddings").mkdir(parents=True)
    (root / "work" / "llm-rag").mkdir(parents=True)
    course("check")
    assert capsys.readouterr().err.count("uv sync --group retrieval") == 1 and state["runs"] == []


@pytest.fixture
def groups_course(retrieval_course, monkeypatch):
    """retrieval_course plus a module like 41 (needs_groups only) and one like 44 (multimodal
    models); the multimodal group counts as installed once the fake `uv sync` has run."""
    root, state, course = retrieval_course
    for slug in ("llm-training-basics", "llm-multimodal"):
        (root / "modules" / slug).mkdir()
    with (root / "curriculum.toml").open("a") as f:
        f.write('\n[[module]]\nslug = "llm-training-basics"\ntitle = "Training"\n'
                'needs_groups = ["retrieval"]\n'
                '\n[[module]]\nslug = "llm-multimodal"\ntitle = "Multimodal"\n'
                'needs_models = ["whisper-tiny", "kitten-tts"]\n')
    real = embeddings.group_installed
    monkeypatch.setattr(embeddings, "group_installed",
                        lambda g: bool(state["runs"]) if g == "multimodal" else real(g))
    return root, state, course


def test_a_module_that_only_trains_gets_pytorch_too(groups_course, capsys):
    root, state, course = groups_course
    assert course("start", "llm-training-basics") == 0
    out = capsys.readouterr().out
    assert "'llm-training-basics' trains a model with PyTorch on your computer" in out
    assert state["runs"] == [(["/usr/bin/uv", "sync", "--group", "retrieval"], root)]


def test_one_sync_installs_every_group_the_started_modules_need(groups_course, capsys):
    """`uv sync --group multimodal` alone would remove the retrieval group an earlier module
    needs: the one command names both."""
    root, state, course = groups_course
    state["installed"] = True  # the retrieval group is already here, for llm-embeddings
    (root / "work" / "llm-embeddings").mkdir(parents=True)
    assert course("start", "llm-multimodal") == 0
    out = capsys.readouterr().out
    assert "installing faster-whisper and sherpa-onnx" in out
    assert "$ uv sync --group retrieval --group multimodal" in out
    assert "✓ faster-whisper and sherpa-onnx are installed." in out
    assert state["runs"] == [(["/usr/bin/uv", "sync", "--group", "retrieval", "--group",
                               "multimodal"], root)]
    assert course("check", "llm-multimodal") is not None and len(state["runs"]) == 1  # installed


def test_without_other_started_modules_only_the_needed_group_is_installed(groups_course, capsys):
    root, state, course = groups_course
    state["installed"] = True
    assert course("start", "llm-multimodal") == 0
    assert state["runs"] == [(["/usr/bin/uv", "sync", "--group", "multimodal"], root)]


def test_in_ci_a_missing_multimodal_group_names_the_whole_command(groups_course, monkeypatch,
                                                                 capsys):
    root, state, course = groups_course
    monkeypatch.setenv("CI", "true")
    for slug in ("llm-embeddings", "llm-multimodal"):
        (root / "work" / slug).mkdir(parents=True)
    course("check")
    err = capsys.readouterr().err
    assert "needs PyTorch and sentence-transformers and faster-whisper and sherpa-onnx" in err
    assert "uv sync --group retrieval --group multimodal" in err and state["runs"] == []


def test_an_unknown_group_is_named(groups_course, capsys):
    root, state, course = groups_course
    with (root / "curriculum.toml").open("a") as f:
        f.write('\n[[module]]\nslug = "llm-typo"\ntitle = "Typo"\nneeds_groups = ["multimodel"]\n')
    (root / "modules" / "llm-typo").mkdir()
    assert course("start", "llm-typo") == 1
    err = capsys.readouterr().err
    assert "multimodel" in err and "retrieval, multimodal" in err and state["runs"] == []


def test_a_retrieval_group_from_before_peft_is_topped_up_honestly(retrieval_course, monkeypatch,
                                                                   capsys):
    """Learners on modules 31-39 installed the group before peft joined it: they're told peft is
    new, not that a plain `uv sync` removed their packages."""
    root, state, course = retrieval_course
    monkeypatch.setattr(embeddings, "missing_packages",
                        lambda g: [] if state["runs"] else ["peft"])
    (root / "work" / "llm-embeddings").mkdir(parents=True)
    course("check")
    out = capsys.readouterr().out
    assert "now include peft" in out and "removes them" not in out
    assert "$ uv sync --group retrieval" in out and len(state["runs"]) == 1
    monkeypatch.setenv("CI", "true")
    state.update(installed=False, runs=[])
    monkeypatch.setattr(embeddings, "missing_packages", lambda g: ["peft"])
    course("check")
    assert "needs peft" in capsys.readouterr().err and state["runs"] == []


def test_intel_macs_check_grades_the_rest_and_refuses_the_retrieval_modules(
        retrieval_course, monkeypatch, capsys):
    root, state, course = retrieval_course
    for slug in ("git-commits", "llm-embeddings", "llm-rag"):
        (root / "work" / slug).mkdir(parents=True)
    monkeypatch.setattr(embeddings, "intel_mac", lambda: True)
    json_path = root / "report.json"
    assert course("check", "--json", str(json_path)) == 1
    graded = [m["slug"] for m in json.loads(json_path.read_text())["modules"]]
    assert graded == ["git-commits"]
    assert capsys.readouterr().err.count("Intel Macs") == 1
    assert course("check", "llm-rag") == 1
    assert state["runs"] == []


@pytest.mark.parametrize("command", [["start", "llm-embeddings"], ["live", "llm-embeddings"],
                                     ["fake-llm", "llm-embeddings"]])
def test_intel_macs_are_refused_kindly(retrieval_course, monkeypatch, capsys, command):
    root, state, course = retrieval_course
    (root / "modules" / "llm-embeddings" / "fake_llm.json").write_text('{"default": {"text": "hi"}}')
    if command[0] != "start":
        (root / "work" / "llm-embeddings").mkdir(parents=True)
    monkeypatch.setattr(embeddings, "intel_mac", lambda: True)
    assert course(*command) == 1
    err = capsys.readouterr().err
    assert "Intel Macs" in err and "Codespace" in err and "Modules up to 30" in err
    assert state["runs"] == []
    if command[0] == "start":
        assert not (root / "work" / "llm-embeddings").exists()
        assert course("start", "git-commits") == 0  # every other module is unaffected


def test_intel_mac_detection(monkeypatch):
    import platform

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(platform, "machine", lambda: "x86_64")
    assert embeddings.intel_mac()
    with pytest.raises(FriendlyFailure, match="Intel Macs"):
        embeddings.load_model.__wrapped__()
    monkeypatch.setattr(platform, "machine", lambda: "arm64")
    assert not embeddings.intel_mac()
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(platform, "machine", lambda: "x86_64")
    assert not embeddings.intel_mac()


def test_retrieval_installed_here():
    """The platform tests' environment has every group (platform.yml: --all-groups)."""
    assert embeddings.retrieval_installed()


def test_upgrade_delivers_the_corpus():
    from course.cli import COURSE_OWNED

    assert "data" in COURSE_OWNED


# ---------------------------------------------------------------------------------------------
# The frozen corpus


def test_the_corpus_is_a_frozen_snapshot_of_eight_lessons():
    lessons = embeddings.load_corpus()
    assert [lesson["slug"] for lesson in lessons] == [
        "git-commits", "git-branches", "git-undo", "git-conflicts",
        "python-functions", "python-dicts", "python-errors", "python-testing"]
    curriculum = {m["slug"]: m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]}
    for lesson in lessons:
        assert set(lesson) == {"slug", "title", "track", "text"}
        assert lesson["title"] == curriculum[lesson["slug"]]["title"]
        assert lesson["track"] == curriculum[lesson["slug"]]["track"]
        assert lesson["text"].startswith("# ") and "## " in lesson["text"]
    size = embeddings.CORPUS_FILE.stat().st_size
    assert 150_000 <= size <= 200_000, size
    readme = (ROOT / "data" / "README.md").read_text()
    assert "frozen" in readme.lower() and "course-lessons.jsonl" in readme


def test_the_corpus_file_is_one_json_object_per_line():
    lines = embeddings.CORPUS_FILE.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 8 and all(isinstance(json.loads(line), dict) for line in lines)


def test_the_agent_tasks_are_answerable_from_the_lessons_they_name():
    """data/agent-tasks.jsonl (modules 37 and 39): every phrase the answer must say is in the
    named lessons, and none is in the task itself, so repeating the question never passes."""
    lessons = {lesson["slug"]: lesson["text"].lower() for lesson in embeddings.load_corpus()}
    path = ROOT / "data" / "agent-tasks.jsonl"
    tasks = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [t["id"] for t in tasks] == [f"t{n:02d}" for n in range(1, 13)]
    for t in tasks:
        assert set(t) == {"id", "task", "must_say", "lessons", "tools"}, t["id"]
        assert t["lessons"] and set(t["lessons"]) <= set(lessons), t["id"]
        assert "search_lessons" in t["tools"] and set(t["tools"]) <= {"search_lessons", "read_lesson"}
        for phrase in t["must_say"]:
            assert any(phrase.lower() in lessons[s] for s in t["lessons"]), (t["id"], phrase)
            assert phrase.lower() not in t["task"].lower(), (t["id"], phrase)
    assert sum(len(t["lessons"]) > 1 for t in tasks) >= 3  # multi-step tasks, two lessons
    assert any("read_lesson" in t["tools"] for t in tasks)


# ---------------------------------------------------------------------------------------------
# data/finetune-questions.jsonl (modules 41-43): frozen, like the corpus

# data/README.md's table: (train, held_out) per lesson, after cleaning.
FINETUNE_COUNTS = {
    "git-branches": (41, 7), "git-commits": (42, 12), "git-conflicts": (45, 11),
    "git-undo": (45, 12), "python-dicts": (45, 9), "python-errors": (44, 12),
    "python-functions": (44, 12), "python-testing": (42, 12),
}


def test_the_finetune_questions_are_frozen_with_their_split():
    rows = embeddings.load_finetune_questions()
    assert all(list(r) == ["id", "question", "lesson", "answer", "split"] for r in rows)
    ids = [r["id"] for r in rows]
    assert all(re.fullmatch(r"q\d{3}", i) for i in ids) and ids == sorted(set(ids))
    assert all(r["question"].strip() and r["answer"].strip() for r in rows)
    counts = {lesson: (sum(r["lesson"] == lesson and r["split"] == "train" for r in rows),
                       sum(r["lesson"] == lesson and r["split"] == "held_out" for r in rows))
              for lesson in FINETUNE_COUNTS}
    assert counts == FINETUNE_COUNTS and len(rows) == 435
    corpus = {lesson["slug"] for lesson in embeddings.load_corpus()}
    assert embeddings.finetune_labels() == sorted(corpus) == sorted(FINETUNE_COUNTS)
    held = embeddings.load_finetune_questions("held_out")
    assert len(held) == 87 and {r["split"] for r in held} == {"held_out"}
    assert len(embeddings.load_finetune_questions("train")) == 348
    with pytest.raises(ValueError, match="split"):
        embeddings.load_finetune_questions("test")


def test_the_finetune_questions_have_no_duplicates_or_keys():
    rows = embeddings.load_finetune_questions()
    norm = [" ".join(re.sub(r"[^a-z0-9 ]", " ", r["question"].lower()).split()) for r in rows]
    assert len(set(norm)) == len(norm)
    text = embeddings.FINETUNE_FILE.read_text(encoding="utf-8")
    assert not re.search(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", text)  # no email addresses
    from course.testing import KEY_PATTERNS

    assert not any(pattern.search(text) for _, pattern in KEY_PATTERNS)
