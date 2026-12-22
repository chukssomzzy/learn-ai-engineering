"""The shared course assistant (tests/assistant_base/assistant.py) that modules 45-50 copy into
their starters, driven end to end by its fake-model fragment (tests/assistant_base/fake_llm.json).

Each test runs a copy of the assistant from a made-up course folder in tmp_path
(<tmp>/work/demo/assistant.py), so the real course folder's .env and .cache/ never leak in.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import uuid
from pathlib import Path

import httpx
import pytest

from course.testing import fake_llm

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "tests" / "assistant_base"
CANONICAL = BASE / "assistant.py"
SCRIPT = BASE / "fake_llm.json"
MARKER = '"""Given code: the course assistant.'
SETTINGS = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "LLM_EMBED_MODEL", "LLM_EMBED_DIMENSIONS",
            "ASSISTANT_MIN_SCORE", "ASSISTANT_CORPUS", "ASSISTANT_CACHE", "LLM_TIMEOUT",
            "ASSISTANT_EMBED_BATCH")


@pytest.fixture
def assistant(tmp_path, monkeypatch):
    """A copy of the assistant in <tmp>/work/demo/, loaded as a module, with no settings yet."""
    folder = tmp_path / "work" / "demo"
    folder.mkdir(parents=True)
    shutil.copy(CANONICAL, folder / "assistant.py")
    for name in SETTINGS:  # also undoes whatever load_dotenv() sets during the test
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ASSISTANT_CORPUS", str(ROOT / "data" / "course-lessons.jsonl"))
    monkeypatch.setenv("ASSISTANT_CACHE", str(tmp_path / "cache"))
    spec = importlib.util.spec_from_file_location(f"assistant_{uuid.uuid4().hex}",
                                                  folder / "assistant.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def point_at(monkeypatch, llm, **extra):
    """The settings a check gives the learner's code: the fake's URL, key and models."""
    values = {"LLM_BASE_URL": llm.base_url, "LLM_API_KEY": "course-test-key",
              "LLM_MODEL": "course-model", "LLM_EMBED_MODEL": "course-embed", **extra}
    for name, value in values.items():
        monkeypatch.setenv(name, value)


def test_it_answers_three_questions_with_real_citations(assistant, monkeypatch):
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        settings = assistant.load_settings()
        with assistant.connect(settings) as client:
            index = assistant.build_index(client, settings)
            results = [assistant.answer(client, index, settings, q) for q in (
                "How do I undo my last commit?", "What does a KeyError mean?",
                "How do I run one test file with pytest?")]
        chats = llm.model_requests
        batches = [len(r["body"]["input"]) for r in llm.embedding_requests]
    assert len(index["chunks"]) == 256 and index["embedded"] == 256
    assert batches == [100, 100, 56, 1, 1, 1]  # the index in batches of 100, then each question
    assert [r["rule"] for r in chats] == ["undo-grounded", "keyerror-grounded", "one-test-grounded"]
    assert [r["citations"] for r in results] == [
        ["git-undo#8", "git-undo#9"],
        ["python-errors#6"],  # it also cites python-errors#5, which wasn't retrieved: dropped
        ["python-testing#7"]]
    first = results[0]
    assert set(first) == {"question", "answer", "citations", "chunks", "model", "usage"}
    assert first["answer"].startswith("Run `git reset --soft HEAD~1`")
    assert first["model"] == "course-model" and first["usage"]["prompt_tokens"] == 1180
    assert [c["id"] for c in first["chunks"]][0] == "git-undo#8" and len(first["chunks"]) == 4
    assert first["chunks"][0]["score"] > first["chunks"][-1]["score"]
    sent = chats[0]["body"]["messages"]
    assert sent[0]["content"] == assistant.SYSTEM
    assert sent[1]["content"].startswith('<chunk id="git-undo#8" title="')
    assert sent[1]["content"].endswith("\n\nQuestion: How do I undo my last commit?")


def test_off_topic_says_i_dont_know_without_calling_the_model(assistant, monkeypatch):
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        settings = assistant.load_settings()
        with assistant.connect(settings) as client:
            index = assistant.build_index(client, settings)
            pasta = assistant.answer(client, index, settings, "What's a good recipe for pasta?")
            strict = assistant.answer(client, index, {**settings, "min_score": 0.9},
                                      "How do I undo my last commit?")
        chats = llm.model_requests
    assert pasta["answer"] == assistant.NO_ANSWER and pasta["citations"] == []
    assert pasta["model"] is None and pasta["usage"] is None and len(pasta["chunks"]) == 4
    assert pasta["chunks"][0]["score"] < assistant.MIN_SCORE - 0.05  # bge: about 0.62
    assert strict["answer"] == assistant.NO_ANSWER
    assert chats == []  # the fake saw no chat request at all
    assert settings["min_score"] == assistant.MIN_SCORE == 0.70


def test_the_min_score_comes_from_the_environment(assistant, monkeypatch):
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm, ASSISTANT_MIN_SCORE="0.55", LLM_EMBED_DIMENSIONS="768")
        settings = assistant.load_settings()
    assert settings["min_score"] == 0.55 and settings["embed_dimensions"] == 768
    monkeypatch.setenv("ASSISTANT_MIN_SCORE", "high")
    with pytest.raises(assistant.AssistantError) as caught:
        assistant.load_settings()
    assert "ASSISTANT_MIN_SCORE a number (like 0.7)" in str(caught.value)


def test_the_cache_makes_a_second_build_embed_nothing(assistant, monkeypatch, capsys, tmp_path):
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        settings = assistant.load_settings()
        with assistant.connect(settings) as client:
            first = assistant.build_index(client, settings)
            sent = len(llm.embedding_requests)
            second = assistant.build_index(client, settings)
            resent = len(llm.embedding_requests) - sent
            short = assistant.build_index(client, {**settings, "embed_dimensions": 128})
        dims_sent = llm.embedding_requests[-1]["body"].get("dimensions")
    err = capsys.readouterr().err
    assert "Indexed 256 chunks: 256 embedded, 0 from the cache." in err
    assert "Indexed 256 chunks: 0 embedded, 256 from the cache." in err
    assert (first["embedded"], second["embedded"], second["cached"]) == (256, 0, 256)
    assert resent == 0 and second["vectors"] == first["vectors"]
    # Another size is another cache: never 384-number vectors where 128 were asked for.
    assert short["embedded"] == 256 and dims_sent == 128 and len(short["vectors"][0]) == 128
    assert sorted(p.name for p in (tmp_path / "cache").iterdir()) == [
        "course-embed-128.json", "course-embed.json"]


def test_a_slow_model_gets_a_longer_timeout_and_smaller_batches(assistant, monkeypatch):
    """A model on a CPU (Ollama) can take minutes per 100 texts: LLM_TIMEOUT and
    ASSISTANT_EMBED_BATCH let the learner give it longer and send it less at a time."""
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        with assistant.connect(assistant.load_settings()) as client:
            assert client.timeout == httpx.Timeout(60)
        monkeypatch.setenv("LLM_TIMEOUT", "600")
        monkeypatch.setenv("ASSISTANT_EMBED_BATCH", "40")
        settings = assistant.load_settings()
        with assistant.connect(settings) as client:
            assert settings["timeout"] == 600 and client.timeout == httpx.Timeout(600)
            assistant.embed(client, "course-embed", [f"text {n}" for n in range(90)])
        assert [len(r["body"]["input"]) for r in llm.embedding_requests] == [40, 40, 10]
        # A settings dict made by hand, with no "timeout", still connects.
        with assistant.connect({k: v for k, v in settings.items() if k != "timeout"}) as client:
            assert client.timeout == httpx.Timeout(60)
    for name, value in (("LLM_TIMEOUT", "ten minutes"), ("ASSISTANT_EMBED_BATCH", "ten")):
        monkeypatch.setenv(name, value)
        with pytest.raises(assistant.AssistantError) as caught:
            assistant.embed_batch() if name == "ASSISTANT_EMBED_BATCH" else assistant.load_settings()
        assert name in str(caught.value)
        monkeypatch.delenv(name)


def test_an_index_that_stops_halfway_carries_on_next_time(assistant, monkeypatch, capsys):
    """The cache is saved after every batch: a timeout on the third batch keeps the first two."""
    script = json.loads(SCRIPT.read_text())
    script["rules"] = [
        {"name": "stops", "when": {"api": "embeddings", "call": 3},
         "reply": {"error": {"status": 504, "message": "Timed out."}}},
    ] + script["rules"]
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm)
        settings = assistant.load_settings()
        with assistant.connect(settings) as client:
            with pytest.raises(assistant.AssistantError):
                assistant.build_index(client, settings)
            again = assistant.build_index(client, settings)
    assert (again["embedded"], again["cached"]) == (56, 200)
    assert "Indexed 256 chunks: 56 embedded, 200 from the cache." in capsys.readouterr().err


def test_embed_reads_geminis_replies_which_leave_out_index_0(assistant):
    """Gemini's OpenAI-compatible endpoint sends {"object", "embedding"} for the first vector, with
    no "index" (protobuf skips a zero), and "index": 1, 2, ... for the rest. Seen 2026-12-22."""
    def gemini(request):
        texts = json.loads(request.content)["input"]
        data = [{"object": "embedding", "embedding": [float(n), 1.0], **({"index": n} if n else {})}
                for n in range(len(texts))]
        return httpx.Response(200, json={"object": "list", "model": "gemini-embedding-001",
                                         "data": list(reversed(data))})
    with httpx.Client(base_url="https://gemini.test/v1", transport=httpx.MockTransport(gemini)) as c:
        vectors = assistant.embed(c, "gemini-embedding-001", ["a", "b", "c"])
    assert vectors == [[0.0, 1.0], [1.0, 1.0], [2.0, 1.0]]


def test_a_429_with_no_retry_after_outlasts_a_one_minute_window(assistant, monkeypatch):
    """Gemini's free tier allows 100 embedded texts a minute and its 429 has no Retry-After: the
    waits must add up to more than a minute, or the third try is refused too."""
    waits, replies = [], iter([429, 429, 200])

    def gemini(request):
        status = next(replies)
        if status == 429:
            return httpx.Response(429, json={"error": {"code": 429, "message": "Quota exceeded."}})
        return httpx.Response(200, json={"data": [{"object": "embedding", "embedding": [1.0]}]})
    monkeypatch.setattr(assistant.time, "sleep", waits.append)
    with httpx.Client(base_url="https://gemini.test/v1", transport=httpx.MockTransport(gemini)) as c:
        assert assistant.embed(c, "gemini-embedding-001", ["a"]) == [[1.0]]
    assert waits == [30, 60] and sum(waits) > 60


def test_a_daily_429_stops_at_once_and_says_tomorrow(assistant, monkeypatch):
    """Gemini's free tier allows 1000 embedded texts a day; its 429 then says "per day". Waiting
    30 s and 60 s can't help, so embed() stops at once (seen 2026-12-22)."""
    waits = []

    def gemini(request):
        return httpx.Response(429, json={"error": {"code": 429, "message": "Quota exceeded for "
                              "metric: embed_content_free_tier_requests. Embed content requests "
                              "per day limit exceeded on Free Tier. Please retry in 18h34m39s."}})
    monkeypatch.setattr(assistant.time, "sleep", waits.append)
    with httpx.Client(base_url="https://gemini.test/v1", transport=httpx.MockTransport(gemini)) as c:
        with pytest.raises(assistant.AssistantError) as caught:
            assistant.embed(c, "gemini-embedding-001", ["a"])
    assert waits == [] and caught.value.status == 429 and "tomorrow" in str(caught.value)
    # embed() keeps nothing, so it never claims to; build_index() saves every batch, and says so.
    assert "saved" not in str(caught.value)


def test_a_daily_429_while_indexing_says_the_vectors_so_far_are_kept(assistant, monkeypatch):
    replies = iter([200, 429])

    def gemini(request):
        texts = json.loads(request.content)["input"]
        if next(replies) == 429:
            return httpx.Response(429, json={"error": {"message": "Embed content requests per "
                                                                  "day limit exceeded."}})
        return httpx.Response(200, json={"data": [{"index": n, "embedding": [1.0, float(n)]}
                                                  for n in range(len(texts))]})
    monkeypatch.setenv("ASSISTANT_EMBED_BATCH", "200")
    settings = {"embed_model": "gemini-embedding-001", "embed_dimensions": None}
    with httpx.Client(base_url="https://gemini.test/v1", transport=httpx.MockTransport(gemini)) as c:
        with pytest.raises(assistant.AssistantError) as caught:
            assistant.build_index(c, settings)
    assert str(caught.value).endswith("(A daily limit: run it again tomorrow. The vectors made so "
                                      "far are saved.)")
    assert len(json.loads(assistant._cache_file(settings).read_text())) == 200


def test_a_missing_setting_names_itself_kindly(assistant, monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:8100/v1")
    monkeypatch.setenv("LLM_API_KEY", "course-test-key")
    monkeypatch.setenv("LLM_MODEL", "course-model")
    with pytest.raises(assistant.AssistantError) as caught:
        assistant.load_settings()
    assert str(caught.value) == ("LLM_EMBED_MODEL isn't set. Copy .env.example to .env in "
                                 "work/demo/ (see the lesson).")
    assert caught.value.status is None
    # The module's own .env fills it in.
    (Path(assistant.__file__).parent / ".env").write_text("LLM_EMBED_MODEL=course-embed\n")
    assert assistant.load_settings()["embed_model"] == "course-embed"


def test_embed_waits_out_a_429_keeps_the_order_and_names_other_errors(assistant, monkeypatch):
    script = json.loads(SCRIPT.read_text())
    script["embedding_models"] = ["course-embed", "course-embed-down"]
    script["rules"] = [
        {"name": "limited", "when": {"api": "embeddings", "call": 1},
         "reply": {"error": {"status": 429, "message": "Slow down.", "retry_after": 0}}},
        {"name": "down", "when": {"api": "embeddings", "model": "course-embed-down"},
         "reply": {"error": {"status": 503, "message": "Embeddings are down."}}},
        {"name": "chat-down", "when": {"last_user": "broken"},
         "reply": {"error": {"status": 503, "message": "The model is overloaded."}}},
    ] + script["rules"]
    texts = [f"Question number {n} about git and Python." for n in range(150)]
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm, LLM_BASE_URL=llm.base_url + "/")  # a trailing slash works too
        settings = assistant.load_settings()
        with assistant.connect(settings) as client:
            vectors = assistant.embed(client, "course-embed", texts)
            one = assistant.embed(client, "course-embed", [texts[120]])[0]
            with pytest.raises(assistant.AssistantError) as embed_error:
                assistant.embed(client, "course-embed-down", ["x"])
            with pytest.raises(assistant.AssistantError) as chat_error:
                assistant.chat(client, "course-model", [{"role": "user", "content": "broken"}])
        statuses = [(len(r["body"]["input"]), r["status"]) for r in llm.embedding_requests]
        chats = len(llm.model_requests)
    assert statuses[:3] == [(100, 429), (100, 200), (50, 200)]
    assert len(vectors) == 150 and len(vectors[0]) == 384
    assert max(abs(a - b) for a, b in zip(vectors[120], one)) < 1e-4  # in the order given
    assert embed_error.value.status == 503 and embed_error.value.message == "Embeddings are down."
    assert str(chat_error.value) == "the model API answered 503: The model is overloaded."
    assert chats == 1  # chat() never retries


def test_main_prints_the_answer_and_its_sources(assistant, monkeypatch, capsys):
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        assistant.main("How do I run one test file with pytest?")
    out = capsys.readouterr().out
    assert out.startswith("Name the file after pytest")
    assert "Sources:\n  python-testing#7  " in out


def test_every_starter_copy_is_identical_to_the_canonical_one():
    """Modules 45-50 ship tests/assistant_base/assistant.py unchanged in their starter/. Any
    starter assistant.py that starts with the marker docstring must be a byte-for-byte copy."""
    canonical = CANONICAL.read_bytes()
    assert canonical.decode().startswith(MARKER)
    stale = []
    for copy in sorted((ROOT / "modules").glob("*/starter/assistant.py")):
        if copy.read_text().startswith(MARKER) and copy.read_bytes() != canonical:
            stale.append(str(copy.relative_to(ROOT)))
    assert not stale, (
        f"These copies of the course assistant differ from {CANONICAL.relative_to(ROOT)}: "
        f"{', '.join(stale)}. Change the canonical copy, then copy it over each of them, e.g. "
        f"cp {CANONICAL.relative_to(ROOT)} {stale[0]}")
