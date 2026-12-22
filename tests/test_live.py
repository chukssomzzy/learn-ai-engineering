"""`uv run course live <slug>` (src/course/live.py) and course.testing.expect_live_run.

A second local stdlib server stands in for a real provider, so nothing here uses the internet.
Keys are made-up strings that look like no real provider's key.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest

from course import live
from course.config import load_curriculum
from course.testing import FriendlyFailure, expect_live_run, fake_llm

ROOT = Path(__file__).resolve().parents[1]
LIVE_KEY = "my-live-key-1234567890"  # stands in for a learner's real key
SLUG = "llm-demo"
RECORD_KEYS = {"slug", "when", "upstream_host", "calls"}
CALL_KEYS = {"path", "status", "model", "response_id", "finish_reason", "usage", "reply_preview",
             "seconds", "message_count"}


# --------------------------------------------------------------------------------- a "real" provider


class Provider(ThreadingHTTPServer):
    """A pretend real provider: OpenAI-style chat (streamed or not) and Anthropic-style messages.

    `seen` keeps the headers and paths it received. With `gate` set, a stream pauses after its
    first event until the gate opens, so a test can prove events pass through as they arrive.
    A request for the model `slow-model` waits until `release` is set, like a model still loading.
    """

    daemon_threads = True

    def __init__(self, gate: threading.Event | None = None):
        super().__init__(("127.0.0.1", 0), ProviderHandler)
        self.seen: list[dict] = []
        self.gate = gate
        self.release = threading.Event()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}/v1"


class ProviderHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.seen.append({"path": self.path, "headers": dict(self.headers.items())})
        if body.get("model") == "slow-model":
            self.server.release.wait(10)
        auth = self.headers.get("Authorization") or self.headers.get("x-api-key") or ""
        if "wrong" in auth:
            return self.send_json(401, {"error": {
                "message": f"Incorrect API key provided: {auth}. Also not a key: sk-" + "proj-" + "Q" * 30,
                "type": "invalid_request_error", "param": None, "code": "invalid_api_key"}})
        if self.path.startswith("/v1/messages"):
            return self.send_json(200, {
                "id": "msg_real_1", "type": "message", "role": "assistant", "model": "claude-real",
                "content": [{"type": "text", "text": "Bonjour from the messages API."}],
                "stop_reason": "end_turn", "stop_sequence": None,
                "usage": {"input_tokens": 9, "output_tokens": 6}})
        if self.path.endswith("/embeddings"):  # like Gemini's or Ollama's OpenAI-compatible one
            texts = body["input"] if isinstance(body["input"], list) else [body["input"]]
            return self.send_json(200, {
                "object": "list", "model": body["model"],
                "data": [{"object": "embedding", "index": i, "embedding": [0.0123456789] * 768}
                         for i in range(len(texts))],
                "usage": {"prompt_tokens": 4 * len(texts), "total_tokens": 4 * len(texts)}})
        if body.get("stream"):
            return self.send_stream()
        n = len(body["messages"])
        self.send_json(200, {
            "id": "chatcmpl-real-1", "object": "chat.completion", "created": 1, "model": "real-model-1",
            "choices": [{"index": 0, "finish_reason": "stop", "logprobs": None,
                         "message": {"role": "assistant", "content": f"A real answer to {n} message(s).",
                                     "refusal": None}}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18,
                      "completion_tokens_details": {"reasoning_tokens": 3}}})

    def send_json(self, status, data):
        raw = json.dumps(data).encode()
        self.send_response_only(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def send_stream(self):
        def chunk(delta, finish=None, usage=None):
            c = {"id": "chatcmpl-real-2", "object": "chat.completion.chunk", "model": "real-model-1",
                 "choices": [] if usage else [{"index": 0, "delta": delta, "finish_reason": finish}]}
            if usage:
                c["usage"] = usage
            return f"data: {json.dumps(c)}\n\n".encode()

        events = [chunk({"role": "assistant", "content": ""}), chunk({"content": "Streamed"}),
                  chunk({"content": " for real."}), chunk({}, "stop"),
                  chunk(None, usage={"prompt_tokens": 5, "completion_tokens": 4, "total_tokens": 9}),
                  b"data: [DONE]\n\n"]
        self.send_response_only(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        for i, event in enumerate(events):
            self.wfile.write(f"{len(event):x}\r\n".encode() + event + b"\r\n")
            self.wfile.flush()
            if i == 1 and self.server.gate is not None:
                self.server.gate.wait(10)
        self.wfile.write(b"0\r\n\r\n")

    def log_message(self, *args):
        pass


@pytest.fixture
def provider():
    server = Provider()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


# --------------------------------------------------------------------------------- a learner's repo

HELPER = '''
import json, os, urllib.request

base, key, model = os.environ["LLM_BASE_URL"], os.environ["LLM_API_KEY"], os.environ["LLM_MODEL"]

def post(url, body, headers):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    return urllib.request.urlopen(req, timeout=30)

auth = {"Authorization": "Bearer " + key}
msgs = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Hi"}]
with post(base + "/chat/completions?trace=" + key, {"model": model, "messages": msgs}, auth) as r:
    print(json.load(r)["choices"][0]["message"]["content"])
text = ""
with post(base + "/chat/completions", {"model": model, "messages": msgs[1:], "stream": True,
                                        "stream_options": {"include_usage": True}}, auth) as r:
    for line in r:
        line = line.decode().strip()
        if line.startswith("data: ") and line != "data: [DONE]":
            for choice in json.loads(line[6:])["choices"]:
                text += choice["delta"].get("content") or ""
print(text)
root = base.rsplit("/v1", 1)[0]
with post(root + "/v1/messages", {"model": model, "max_tokens": 50, "messages": msgs[1:]},
          {"x-api-key": key, "anthropic-version": "2026-10-21"}) as r:
    print(json.load(r)["content"][0]["text"])
'''


def git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", *args],
                       cwd=repo, capture_output=True, text=True, check=True)
    return r.stdout


def make_repo(tmp_path: Path, live_command: str | None = "default", program: str = HELPER) -> Path:
    repo = tmp_path / "learner"
    (repo / "work" / SLUG).mkdir(parents=True)
    if live_command == "default":
        live_command = f"{shlex.quote(sys.executable)} work/{SLUG}/helper.py"
    entry = f'[[module]]\nslug = "{SLUG}"\ntitle = "Demo"\ntrack = "LLM"\n'
    if live_command:
        entry += f"live = {json.dumps(live_command)}\n"
    (repo / "curriculum.toml").write_text(entry)
    (repo / "work" / SLUG / "helper.py").write_text(program)
    git(repo, "init", "-q")
    return repo


def write_env(repo: Path, base_url: str, key: str = LIVE_KEY, model: str = "real-model-1") -> None:
    (repo / ".env").write_text(f"LLM_BASE_URL={base_url}\nLLM_API_KEY={key}\nLLM_MODEL={model}\n")


def course_live(repo: Path) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "COURSE_")) and k not in live.VARIABLES}
    env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run([sys.executable, "-m", "course", "live", SLUG, "--course-root", str(repo),
                           "--work-root", str(repo)], cwd=repo, env=env, capture_output=True,
                          text=True, timeout=120)


def record_of(repo: Path) -> tuple[dict, str]:
    text = (repo / "work" / SLUG / "live_run.json").read_text()
    return json.loads(text), text


# --------------------------------------------------------------------------------- the command


def test_live_run_records_what_came_back_and_never_the_key(tmp_path, provider):
    repo = make_repo(tmp_path)
    write_env(repo, provider.base_url)
    r = course_live(repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "A real answer to 2 message(s)." in r.stdout  # the program's own output
    assert "Streamed for real." in r.stdout and "Bonjour from the messages API." in r.stdout
    assert f"3 call(s) to 127.0.0.1:{provider.server_address[1]}" in r.stdout
    assert "Model: claude-real, real-model-1. Tokens: 25 in, 17 out (3 of them reasoning)." in r.stdout
    assert f"Saved work/{SLUG}/live_run.json" in r.stdout

    record, text = record_of(repo)
    assert set(record) == RECORD_KEYS
    assert record["slug"] == SLUG and record["upstream_host"] == f"127.0.0.1:{provider.server_address[1]}"
    assert record["when"].endswith("Z") and record["when"][:4].isdigit()
    plain, streamed, messages = record["calls"]
    assert all(set(c) == CALL_KEYS for c in record["calls"])
    assert plain["path"] == "/v1/chat/completions"  # no query string: it may hold a key
    assert plain["status"] == 200 and plain["model"] == "real-model-1"
    assert plain["response_id"] == "chatcmpl-real-1" and plain["finish_reason"] == "stop"
    assert plain["usage"]["completion_tokens_details"]["reasoning_tokens"] == 3
    assert plain["reply_preview"] == "A real answer to 2 message(s)." and plain["message_count"] == 2
    assert isinstance(plain["seconds"], float)
    assert streamed["reply_preview"] == "Streamed for real." and streamed["finish_reason"] == "stop"
    assert streamed["usage"] == {"prompt_tokens": 5, "completion_tokens": 4, "total_tokens": 9}
    assert streamed["response_id"] == "chatcmpl-real-2" and streamed["message_count"] == 1
    assert messages["path"] == "/v1/messages" and messages["model"] == "claude-real"
    assert messages["finish_reason"] == "end_turn" and messages["usage"]["output_tokens"] == 6

    # The key went to the provider, headers and all...
    assert provider.seen[0]["headers"]["Authorization"] == f"Bearer {LIVE_KEY}"
    assert provider.seen[0]["path"] == f"/v1/chat/completions?trace={LIVE_KEY}"
    assert {k.lower(): v for k, v in provider.seen[2]["headers"].items()}["x-api-key"] == LIVE_KEY
    # ...but never into the record, nor any header.
    assert LIVE_KEY not in text and LIVE_KEY[:12] not in text
    assert "authorization" not in text.lower() and "x-api-key" not in text.lower()


def test_streaming_passes_through_as_it_arrives():
    gate = threading.Event()
    upstream = Provider(gate)
    threading.Thread(target=upstream.serve_forever, daemon=True).start()
    proxy = live.start_proxy(upstream.base_url, secrets=[LIVE_KEY])
    try:
        body = {"model": "m", "messages": [{"role": "user", "content": "Hi"}], "stream": True}
        with httpx.stream("POST", f"{proxy.base_url}/chat/completions", json=body, timeout=10,
                          headers={"Authorization": f"Bearer {LIVE_KEY}"}) as r:
            assert r.headers["content-type"] == "text/event-stream"
            lines = r.iter_lines()
            first = next(line for line in lines if line)
            # The provider is still holding the rest back: this event came through on its own.
            assert '"role": "assistant"' in first and not gate.is_set()
            gate.set()
            rest = [line for line in lines if line]
        assert rest[-1] == "data: [DONE]" and len(rest) == 5
        call = proxy.calls[0]
        assert call["reply_preview"] == "Streamed for real." and call["usage"]["total_tokens"] == 9
    finally:
        gate.set()
        proxy.shutdown()
        proxy.server_close()
        upstream.shutdown()
        upstream.server_close()


def test_an_error_reply_is_recorded_without_the_key(tmp_path, provider):
    repo = make_repo(tmp_path)
    write_env(repo, provider.base_url, key="wrong-key-0987654321")
    r = course_live(repo)
    assert r.returncode == 1
    assert "no call succeeded" in r.stderr and "401/403" in r.stderr
    record, text = record_of(repo)
    assert record["calls"][0]["status"] == 401
    assert "Incorrect API key provided: Bearer ***" in record["calls"][0]["reply_preview"]
    assert "wrong-key-0987654321" not in text and "sk-" + "proj-" not in text


@pytest.mark.parametrize("env_text,words", [
    (None, "There's no .env file"),
    ("LLM_BASE_URL=https://example.test/v1\nLLM_MODEL=m\n", "no value for LLM_API_KEY"),
    ("LLM_BASE_URL=\nLLM_API_KEY=k\nLLM_MODEL=\n", "no value for LLM_BASE_URL, LLM_MODEL"),
    ("LLM_BASE_URL=https://example.test/v1\nLLM_API_KEY=course-test-key\nLLM_MODEL=m\n",
     "the course's practice key"),
    ("LLM_BASE_URL=http://127.0.0.1:8100/v1\nLLM_API_KEY=k\nLLM_MODEL=m\n", "the course's fake model"),
    ("LLM_BASE_URL=http://localhost:8100/v1\nLLM_API_KEY=k\nLLM_MODEL=m\n", "the course's fake model"),
    ("LLM_BASE_URL=example.test/v1\nLLM_API_KEY=k\nLLM_MODEL=m\n", "isn't a web address"),
])
def test_refusals_before_anything_runs(tmp_path, env_text, words):
    repo = make_repo(tmp_path)
    if env_text is not None:
        (repo / ".env").write_text(env_text)
    r = course_live(repo)
    assert r.returncode == 1 and words in r.stderr, r.stderr
    assert "Ollama" in r.stderr or "no value" in r.stderr
    assert not (repo / "work" / SLUG / "live_run.json").exists()


def test_ollama_on_localhost_is_allowed(tmp_path):
    (tmp_path / ".env").write_text("LLM_BASE_URL=http://localhost:11434/v1\nLLM_API_KEY=ollama\n"
                                   "LLM_MODEL=qwen2.5:0.5b\n")
    assert live.read_env(tmp_path) == {"LLM_BASE_URL": "http://localhost:11434/v1",
                                       "LLM_API_KEY": "ollama", "LLM_MODEL": "qwen2.5:0.5b"}
    assert live.upstream_host("https://user:secret@example.test:8443/v1") == "example.test:8443"


def test_llama_cpps_docker_port_8080_is_allowed(tmp_path):
    """Module 49: llama.cpp's Docker image listens on 8080 (the binary's own default is 9931)."""
    (tmp_path / ".env").write_text("LLM_BASE_URL=http://localhost:8080/v1\nLLM_API_KEY=none\n"
                                   "LLM_MODEL=SmolLM2-360M-Instruct-Q4_K_M\n")
    assert live.read_env(tmp_path)["LLM_BASE_URL"] == "http://localhost:8080/v1"


BATCH_INDEXER = '''
import json, os, urllib.request

base, key = os.environ["LLM_BASE_URL"], os.environ["LLM_API_KEY"]

def post(path, body):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

chunks = [f"chunk {n} of the lessons" for n in range(256)]
vectors = []
for start in range(0, len(chunks), 100):  # the shared assistant's batches
    vectors += post("/embeddings", {"model": os.environ["LLM_EMBED_MODEL"],
                                    "input": chunks[start:start + 100]})["data"]
print(len(vectors), "chunks indexed")
reply = post("/chat/completions", {"model": os.environ["LLM_MODEL"],
                                   "messages": [{"role": "user", "content": "How do I undo?"}]})
print(reply["choices"][0]["message"]["content"])
'''


def test_an_index_embedded_in_batches_is_one_record_entry_per_request(tmp_path, provider):
    """Batch 5's live runs embed the whole corpus (256 chunks) through the proxy before they
    chat: the record gets one short entry per request, never the vectors."""
    repo = make_repo(tmp_path, program=BATCH_INDEXER)
    with (repo / "curriculum.toml").open("a") as fh:
        fh.write('live_needs = ["LLM_EMBED_MODEL"]\n')
    write_env(repo, provider.base_url)
    with (repo / ".env").open("a") as fh:
        fh.write("LLM_EMBED_MODEL=real-embedder\n")
    r = course_live(repo)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "256 chunks indexed" in r.stdout and "A real answer to 1 message(s)." in r.stdout
    record, text = record_of(repo)
    assert [(c["path"], c["reply_preview"]) for c in record["calls"]] == [
        ("/v1/embeddings", "100 vectors of 768 numbers"),
        ("/v1/embeddings", "100 vectors of 768 numbers"),
        ("/v1/embeddings", "56 vectors of 768 numbers"),
        ("/v1/chat/completions", "A real answer to 1 message(s)."),
    ]
    assert "0.0123" not in text and len(text) < 3000
    assert "4 call(s) to 127.0.0.1" in r.stdout and "Model: real-embedder, real-model-1" in r.stdout


def test_the_fake_is_detected_and_refused(tmp_path):
    repo = make_repo(tmp_path)
    with fake_llm({"default": {"text": "I'm the fake."}}) as fake:
        write_env(repo, fake.base_url)
        program = HELPER.split("text = \"\"")[0]  # just the first call
        (repo / "work" / SLUG / "helper.py").write_text(program)
        r = course_live(repo)
    assert r.returncode == 1
    assert "course's fake model, not a real one" in r.stderr
    assert "I'm the fake." in r.stdout  # the program ran, but the run doesn't count
    assert not (repo / "work" / SLUG / "live_run.json").exists()


def test_fake_replies_carry_the_fake_header():
    with fake_llm({"default": {"text": "x"}}) as fake:
        body = {"model": "course-model", "messages": [{"role": "user", "content": "Hi"}]}
        headers = {"Authorization": "Bearer course-test-key"}
        plain = httpx.post(f"{fake.base_url}/chat/completions", json=body, headers=headers)
        streamed = httpx.post(f"{fake.base_url}/chat/completions", json={**body, "stream": True},
                              headers=headers)
        error = httpx.post(f"{fake.base_url}/chat/completions", json=body)
        models = httpx.get(f"{fake.base_url}/models", headers=headers)
    for r in (plain, streamed, error, models):
        assert r.headers["x-course-fake"] == "1"


def test_other_refusals(tmp_path, provider):
    no_live = make_repo(tmp_path / "a", live_command=None)
    write_env(no_live, provider.base_url)
    r = course_live(no_live)
    assert r.returncode == 1 and "has no live run" in r.stderr

    not_started = make_repo(tmp_path / "b")
    write_env(not_started, provider.base_url)
    (not_started / "work" / SLUG / "helper.py").unlink()
    (not_started / "work" / SLUG).rmdir()
    r = course_live(not_started)
    assert r.returncode == 1 and f"uv run course start {SLUG}" in r.stderr

    silent = make_repo(tmp_path / "c", program="print('I forgot to call the model')\n")
    write_env(silent, provider.base_url)
    r = course_live(silent)
    assert r.returncode == 1 and "didn't call the model" in r.stderr
    assert not (silent / "work" / SLUG / "live_run.json").exists()

    crashing = make_repo(tmp_path / "d", program=HELPER + "\nraise SystemExit(3)\n")
    write_env(crashing, provider.base_url)
    r = course_live(crashing)
    assert r.returncode == 1 and "exited with an error (code 3)" in r.stderr
    assert (crashing / "work" / SLUG / "live_run.json").exists()


TIMES_OUT = '''
import json, os, urllib.request

req = urllib.request.Request(os.environ["LLM_BASE_URL"] + "/chat/completions", method="POST",
                             data=json.dumps({"model": os.environ["LLM_MODEL"], "messages": []}).encode(),
                             headers={"Content-Type": "application/json"})
urllib.request.urlopen(req, timeout=0.5)
'''


def test_a_request_that_gets_no_answer_in_time_is_not_called_missing(tmp_path, provider):
    """A program that gave up waiting (a cold local model) did call the model: say so."""
    repo = make_repo(tmp_path, program=TIMES_OUT)
    write_env(repo, provider.base_url, model="slow-model")
    try:
        r = course_live(repo)
    finally:
        provider.release.set()
    assert r.returncode == 1, r.stderr
    assert "TimeoutError" in r.stderr or "timed out" in r.stderr, r.stderr
    assert "sent 1 request(s) to the model, but it stopped before any answer came back" in r.stderr
    assert "Most often the request timed out" in r.stderr
    assert "didn't call the model" not in r.stderr
    assert not (repo / "work" / SLUG / "live_run.json").exists()


def test_the_live_key_is_read_from_the_curriculum(tmp_path):
    repo = make_repo(tmp_path, live_command="uv run python work/llm-demo/helper.py")
    (module,) = load_curriculum(repo)
    assert module.live == "uv run python work/llm-demo/helper.py"
    assert all(m.live is None or m.live.strip() for m in load_curriculum(ROOT))


# --------------------------------------------------------------------------------- expect_live_run


def good_record(**changes) -> dict:
    call = {"path": "/v1/chat/completions", "status": 200, "model": "gemini-2.5-flash",
            "response_id": "abc", "finish_reason": "stop", "usage": {"total_tokens": 9},
            "reply_preview": "Hi", "seconds": 0.8, "message_count": 1}
    return {"slug": SLUG, "when": "2026-12-11T10:00:00Z", "upstream_host": "example.test",
            "calls": [call], **changes}


@pytest.fixture
def learner(tmp_path, monkeypatch):
    repo = tmp_path / "learner"
    (repo / "work" / SLUG).mkdir(parents=True)
    (repo / "README.md").write_text("hi\n")
    git(repo, "init", "-q")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "start")
    monkeypatch.setenv("COURSE_WORK_ROOT", str(repo))
    monkeypatch.setenv("COURSE_WORK_DIR", str(repo / "work" / SLUG))
    monkeypatch.setenv("COURSE_MODULE_DIR", str(tmp_path / "course" / "modules" / SLUG))
    return repo


def commit_record(repo: Path, record: dict | str) -> None:
    path = repo / "work" / SLUG / "live_run.json"
    path.write_text(record if isinstance(record, str) else json.dumps(record))
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "Live run")


def failure(**kwargs) -> str:
    with pytest.raises(FriendlyFailure) as caught:
        expect_live_run(**kwargs)
    return caught.value.friendly


def test_expect_live_run_passes_and_returns_the_record(learner):
    commit_record(learner, good_record())
    record = expect_live_run(see="lesson.md#task-6-run-it-on-a-real-model")
    assert record["calls"][0]["model"] == "gemini-2.5-flash"
    assert expect_live_run(SLUG, min_calls=1) == record


def test_expect_live_run_missing_and_uncommitted(learner):
    assert "There's no work/llm-demo/live_run.json yet" in failure()
    (learner / "work" / SLUG / "live_run.json").write_text(json.dumps(good_record()))
    assert "isn't committed yet" in failure()
    git(learner, "add", ".")
    assert "isn't committed yet" in failure()  # staged isn't committed
    git(learner, "commit", "-q", "-m", "now")
    expect_live_run()


@pytest.mark.parametrize("record,words", [
    ("{not json", "isn't a record"),
    ({"calls": []}, "isn't a record"),
    (good_record(calls="lots"), "isn't a record"),
    (good_record(slug="llm-other"), "records a run of 'llm-other'"),
    (good_record(fake=True), "the course's fake model"),
])
def test_expect_live_run_rejects_bad_records(learner, record, words):
    commit_record(learner, record)
    assert words in failure()


def test_expect_live_run_rejects_fake_models(learner, tmp_path):
    for model in ("course-model", "course-reasoner"):
        record = good_record()
        record["calls"][0]["model"] = model
        commit_record(learner, record)
        assert f"answered by {model}" in failure()
    script_dir = tmp_path / "course" / "modules" / "llm-other"
    script_dir.mkdir(parents=True)
    (script_dir / "fake_llm.json").write_text(json.dumps({"models": ["tiny-fake"]}))
    record = good_record()
    record["calls"][0]["model"] = "tiny-fake"
    commit_record(learner, record)
    assert "answered by tiny-fake" in failure()


def test_expect_live_run_counts_only_successful_calls(learner):
    record = good_record()
    record["calls"].append({**record["calls"][0], "status": 429, "model": None})
    commit_record(learner, record)
    expect_live_run(min_calls=1)
    message = failure(min_calls=2)
    assert "1 successful call(s)" in message and "at least 2" in message and "429" in message


def test_a_failed_run_keeps_an_earlier_good_record(tmp_path, provider):
    repo = make_repo(tmp_path)
    write_env(repo, provider.base_url)
    assert course_live(repo).returncode == 0
    good, _ = record_of(repo)
    write_env(repo, provider.base_url, key="wrong-key-0987654321")
    r = course_live(repo)
    assert r.returncode == 1 and "kept your earlier" in r.stderr and "401/403" in r.stderr
    assert record_of(repo)[0] == good


def test_error_bodies_in_other_shapes_reach_the_preview():
    assert live.summarise_json([{"error": {"message": "API key not valid"}}])["text"] == \
        "error: API key not valid"
    assert live.summarise_json({"error": "model not found"})["text"] == "error: model not found"


def test_status_hints_cover_400_and_502():
    assert "reply_preview" in live._status_hint([400])
    assert "ollama serve" in live._status_hint([502])
    assert "free tier" in live._status_hint([402])


def test_a_daily_429_says_tomorrow_and_a_minute_one_says_wait():
    """Gemini's 429 for its daily embedding quota reads "...per day limit exceeded on Free
    Tier...": waiting a minute can't help, so the hint must say so (seen 2026-12-22)."""
    daily = [{"status": 429, "reply_preview": "error: You exceeded your current quota ... "
              "Embed content requests per day limit exceeded on Free Tier. Please retry in 18h34m"}]
    minute = [{"status": 429, "reply_preview": "error: ... requests per minute limit exceeded"}]
    assert "tomorrow" in live._status_hint([429], daily) and "DAILY" in live._status_hint([429], daily)
    assert "Wait a minute" in live._status_hint([429], minute)
    assert "DAILY" not in live._status_hint([429], minute) and "DAILY" not in live._status_hint([429])
    assert live.PREVIEW >= 600  # Gemini's message names the limit after its first 300 characters


def test_a_trailing_slash_in_the_base_url_still_reaches_the_provider(tmp_path, provider):
    repo = make_repo(tmp_path)
    write_env(repo, provider.base_url + "/")
    r = course_live(repo)
    assert r.returncode == 0, r.stdout + r.stderr
    record, _ = record_of(repo)
    assert all("//" not in c["path"] for c in record["calls"])


# --------------------------------------------------------------------------------- embeddings

EMBEDDER = '''
import json, os, urllib.request
from dotenv import load_dotenv

load_dotenv("work/llm-demo/.env")  # the module's .env first, as learner code does...
load_dotenv(".env")                # ...then the root one; neither overrides a variable already set
base, key = os.environ["LLM_BASE_URL"], os.environ["LLM_API_KEY"]
print("embedding model:", os.environ["LLM_EMBED_MODEL"], "| extra:", os.environ.get("LLM_EXTRA"),
      "| empty one set:", "LLM_EMPTY" in os.environ and bool(os.environ["LLM_EMPTY"]))
req = urllib.request.Request(base + "/embeddings", method="POST",
                             data=json.dumps({"model": os.environ["LLM_EMBED_MODEL"],
                                              "input": ["a", "b", "c"]}).encode(),
                             headers={"Content-Type": "application/json",
                                      "Authorization": "Bearer " + key})
with urllib.request.urlopen(req, timeout=30) as r:
    print(len(json.load(r)["data"]), "vectors")
'''


def test_embedding_calls_are_recorded_without_their_vectors(tmp_path, provider):
    repo = make_repo(tmp_path, program=EMBEDDER)
    write_env(repo, provider.base_url)
    with (repo / ".env").open("a") as fh:
        fh.write("LLM_EMBED_MODEL=real-embedder\nLLM_EXTRA=yes\nLLM_EMPTY=\n")
    (repo / "work" / SLUG / ".env").write_text(
        "LLM_BASE_URL=http://127.0.0.1:8100/v1\nLLM_API_KEY=course-test-key\n"
        "LLM_MODEL=course-model\nLLM_EMBED_MODEL=course-embed\n")
    r = course_live(repo)
    assert r.returncode == 0, r.stdout + r.stderr
    # The root .env's other LLM_* variables beat the module's .env; empty ones aren't sent.
    assert "embedding model: real-embedder | extra: yes | empty one set: False" in r.stdout
    assert "embedding model real-embedder" in r.stdout and "3 vectors" in r.stdout
    record, text = record_of(repo)
    (call,) = record["calls"]
    assert set(call) == CALL_KEYS
    assert call["path"] == "/v1/embeddings" and call["status"] == 200
    assert call["model"] == "real-embedder" and call["finish_reason"] is None
    assert call["usage"] == {"prompt_tokens": 12, "total_tokens": 12}
    assert call["reply_preview"] == "3 vectors of 768 numbers" and call["message_count"] is None
    assert "0.0123" not in text  # never the vectors
    assert "Tokens: 12 in, 0 out" in r.stdout


def test_a_provider_that_reports_no_usage_is_named_not_counted_as_zero():
    from course.live import summary_line
    call = {"status": 200, "model": "gemini-embedding-001", "usage": None}
    line = summary_line({"calls": [call, dict(call)], "upstream_host": "example.com"})
    assert line == ("2 call(s) to example.com. Model: gemini-embedding-001. "
                    "Tokens: not reported by the provider.")


def test_expect_live_run_accepts_embedding_calls(learner):
    call = {"path": "/v1beta/openai/embeddings", "status": 200, "model": "gemini-embedding-001",
            "response_id": None, "finish_reason": None, "usage": {"prompt_tokens": 40, "total_tokens": 40},
            "reply_preview": "24 vectors of 3072 numbers", "seconds": 0.5, "message_count": None}
    commit_record(learner, good_record(calls=[good_record()["calls"][0], call]))
    record = expect_live_run(min_calls=2)
    assert record["calls"][1]["reply_preview"] == "24 vectors of 3072 numbers"
    fake = good_record(calls=[{**call, "model": "course-embed"}])
    commit_record(learner, fake)
    assert "answered by course-embed" in failure()


def test_embedding_previews_never_hold_vectors():
    one = live.summarise_json({"object": "list", "model": "m", "usage": {"prompt_tokens": 1},
                               "data": [{"object": "embedding", "index": 0, "embedding": [0.5] * 384}]})
    assert one == {"model": "m", "response_id": None, "finish_reason": None,
                   "usage": {"prompt_tokens": 1}, "text": "1 vector of 384 numbers"}
    packed = live.summarise_json({"data": [{"embedding": "AAAA"}, {"embedding": "BBBB"}]})
    assert packed["text"] == "2 vectors of base64-encoded numbers"


def test_live_needs_refuses_kindly_before_running(tmp_path, provider):
    repo = make_repo(tmp_path, program="print('it ran')")
    with (repo / "curriculum.toml").open("a") as fh:
        fh.write('live_needs = ["LLM_EMBED_MODEL"]\n')
    write_env(repo, provider.base_url)
    r = course_live(repo)
    assert r.returncode == 1 and "it ran" not in r.stdout and not provider.seen
    for words in ("LLM_EMBED_MODEL", "gemini-embedding-001", "nomic-embed-text",
                  "ollama pull nomic-embed-text", ":free", "next to curriculum.toml"):
        assert words in r.stderr, r.stderr
    with (repo / ".env").open("a") as fh:
        fh.write("LLM_EMBED_MODEL=gemini-embedding-001\n")
    r = course_live(repo)
    assert "it ran" in r.stdout and "needs" not in r.stderr


@pytest.mark.parametrize("env_text", [
    None,
    "LLM_BASE_URL=https://example.test/v1\nLLM_API_KEY=course-test-key\nLLM_MODEL=m\n",
    "LLM_BASE_URL=http://127.0.0.1:8100/v1\nLLM_API_KEY=k\nLLM_MODEL=m\n",
])
def test_refusals_name_the_modules_live_needs(tmp_path, env_text):
    """The no-.env, practice-key and fake-URL refusals name live_needs, with the Ollama model."""
    repo = make_repo(tmp_path, program="print('it ran')")
    with (repo / "curriculum.toml").open("a") as fh:
        fh.write('live_needs = ["LLM_EMBED_MODEL"]\n')
    if env_text is not None:
        (repo / ".env").write_text(env_text)
    r = course_live(repo)
    assert r.returncode == 1 and "it ran" not in r.stdout
    assert "also needs LLM_EMBED_MODEL" in r.stderr, r.stderr
    assert "LLM_EMBED_MODEL=nomic-embed-text, after `ollama pull nomic-embed-text`" in r.stderr


def test_the_ollama_hint_names_only_what_it_knows():
    assert live.ollama_hint() == live.OLLAMA_HINT and live.needs_hint(()) == ""
    assert live.needs_hint(["LLM_MODEL"]) == ""
    other = live.needs_hint(["LLM_RERANK_MODEL"])
    assert "also needs LLM_RERANK_MODEL" in other and "Ollama" not in other


def test_expect_live_run_missing_names_the_modules_live_needs(learner, tmp_path):
    plain = failure()
    assert "LLM_API_KEY and LLM_MODEL, run" in plain and "EMBED" not in plain
    course_root = tmp_path / "course"
    course_root.mkdir(parents=True, exist_ok=True)
    (course_root / "curriculum.toml").write_text(
        f'[[module]]\nslug = "{SLUG}"\ntitle = "Demo"\ntrack = "LLM"\n'
        'live_needs = ["LLM_EMBED_MODEL"]\n')
    message = failure()
    assert message.startswith(f"There's no work/{SLUG}/live_run.json yet"), message
    assert "LLM_API_KEY, LLM_MODEL and LLM_EMBED_MODEL, run" in message, message
    assert "ollama pull nomic-embed-text" in message, message


# ---------------------------------------------------------------------------------------------
# expect_gpu_run: module 43's QLoRA run on a free GPU, from the committed notebook and record

GPU_SLUG = "llm-finetune"
# The spike's run on Colab's free T4 (spikes/cpu-training/qlora-t4-results.json, 2026-12-19).
SPIKE_LOSSES = [2.2031, 1.9012, 1.4951, 1.3079, 1.2276, 1.153, 1.2252, 1.1314, 1.1486, 1.2271,
                1.1523, 1.0197, 0.9507, 1.0641, 0.8792, 0.9312, 0.8885, 1.1587, 0.9852, 0.9025,
                0.9556, 0.8894]


def gpu_record(**changes) -> dict:
    from course.embeddings import load_finetune_questions

    record = {
        "gpu": "Tesla T4",
        "model": "HuggingFaceTB/SmolLM2-1.7B",
        "revision": "effd688a12921b4cc83e3312b6feb579f70f9c71",
        "parameters": 1711376384,
        "versions": {"torch": "2.14.1+cu130", "transformers": "5.27.1", "peft": "0.22.0",
                     "trl": "1.20.0", "bitsandbytes": "0.51.0", "accelerate": "1.16.0"},
        "steps": 110, "train_seconds": 133.4, "peak_gpu_gb": 2.02,
        "loss_log": SPIKE_LOSSES,
        "held_out_ids": [r["id"] for r in load_finetune_questions("held_out")],
        "base": {"valid_json": 0.963, "lesson_accuracy": 0.11},
        "tuned": {"valid_json": 0.991, "lesson_accuracy": 0.624},
    }
    record.update(changes)
    return record


def gpu_notebook(record: dict | None = None, outputs: bool = True) -> dict:
    """A notebook whose outputs print what the record says, as the real one's cells do."""
    r = record or gpu_record()

    def cell(source, *text):
        out = [{"output_type": "stream", "name": "stdout", "text": [t + "\n" for t in text]}]
        return {"cell_type": "code", "execution_count": 1 if outputs else None,
                "metadata": {}, "source": source, "outputs": out if outputs else []}

    losses = [f"{{'loss': {x}, 'epoch': 0.1}}" for x in r["loss_log"]]
    return {"nbformat": 4, "nbformat_minor": 5, "metadata": {}, "cells": [
        {"cell_type": "markdown", "metadata": {}, "source": "# QLoRA on a free GPU"},
        cell("import torch; print(torch.cuda.get_device_name())", r["gpu"]),
        cell("trainer.train()", *losses,
             f"{{'train_runtime': {r['train_seconds']}, 'train_steps': {r['steps']}}}"),
        cell("score(base); score(tuned)",
             f"base: valid JSON {r['base']['valid_json']:.1%}, right lesson {r['base']['lesson_accuracy']:.1%}",
             f"tuned: valid JSON {r['tuned']['valid_json']:.1%}, right lesson {r['tuned']['lesson_accuracy']:.1%}"),
        cell("save the record", json.dumps(r)[:200]),
    ]}


@pytest.fixture
def gpu_learner(learner):
    (learner / "work" / GPU_SLUG).mkdir()
    return learner


def commit_gpu_run(repo: Path, record: dict | str | None = None,
                   notebook: dict | str | None = None) -> None:
    folder = repo / "work" / GPU_SLUG
    record = gpu_record() if record is None else record
    notebook = gpu_notebook(record if isinstance(record, dict) else None) if notebook is None else notebook
    (folder / "gpu_run.json").write_text(record if isinstance(record, str) else json.dumps(record))
    (folder / "qlora.ipynb").write_text(notebook if isinstance(notebook, str) else json.dumps(notebook))
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "GPU run")


def gpu_failure(**kwargs) -> FriendlyFailure:
    from course.testing import expect_gpu_run

    with pytest.raises(FriendlyFailure) as caught:
        expect_gpu_run(GPU_SLUG, **kwargs)
    return caught.value


def test_expect_gpu_run_passes_the_spikes_run_and_returns_the_record(gpu_learner):
    from course.testing import expect_gpu_run

    commit_gpu_run(gpu_learner)
    record = expect_gpu_run(GPU_SLUG, models=["HuggingFaceTB/SmolLM2-1.7B"])
    assert record["tuned"]["lesson_accuracy"] == 0.624 and len(record["held_out_ids"]) == 87
    # A P100 on Kaggle, accuracies printed as plain fractions, a margin it still clears.
    p100 = gpu_record(gpu="Tesla P100-PCIE-16GB")
    nb = gpu_notebook(p100)
    nb["cells"][3]["outputs"][0]["text"] = ["base 0.11\n", "tuned 0.624\n"]
    commit_gpu_run(gpu_learner, p100, nb)
    assert expect_gpu_run(GPU_SLUG, margin=0.4)["gpu"] == "Tesla P100-PCIE-16GB"


def test_expect_gpu_run_names_the_missing_files(gpu_learner):
    error = gpu_failure(see="lesson.md#task-6-qlora-on-a-free-gpu")
    assert "There's no work/llm-finetune/qlora.ipynb and no work/llm-finetune/gpu_run.json" in error.friendly
    assert "Colab or Kaggle" in error.friendly and error.see == "lesson.md#task-6-qlora-on-a-free-gpu"
    folder = gpu_learner / "work" / GPU_SLUG
    (folder / "gpu_run.json").write_text(json.dumps(gpu_record()))
    (folder / "qlora.ipynb").write_text(json.dumps(gpu_notebook()))
    error = gpu_failure(see={"files": "lesson.md#hand-it-in"})
    assert "isn't committed yet" in error.friendly and "git add" in error.friendly
    assert error.see == "lesson.md#hand-it-in"


def test_expect_gpu_run_needs_a_notebook_that_ran(gpu_learner):
    commit_gpu_run(gpu_learner, notebook=gpu_notebook(outputs=False))
    error = gpu_failure(see={"run": "lesson.md#run-every-cell"})
    assert "has no outputs, so it was never run" in error.friendly
    assert error.see == "lesson.md#run-every-cell"
    commit_gpu_run(gpu_learner, notebook="not a notebook")
    assert "isn't a notebook file" in gpu_failure().friendly


@pytest.mark.parametrize("record,words", [
    ("{broken", "isn't the record the notebook's last cell writes"),
    ({"gpu": "Tesla T4"}, "missing or wrong: model, revision"),
    (gpu_record(steps="110"), "missing or wrong: steps"),
    (gpu_record(tuned={"valid_json": 0.99}), "isn't the record"),
    (gpu_record(loss_log=[1.0, "x"]), "isn't the record"),
])
def test_expect_gpu_run_refuses_a_record_it_cant_read(gpu_learner, record, words):
    commit_gpu_run(gpu_learner, record, gpu_notebook())
    assert words in gpu_failure().friendly


@pytest.mark.parametrize("gpu", ["cpu", "MPS", "Apple M3 Max", "", "TPU v2"])
def test_expect_gpu_run_needs_a_cuda_gpu(gpu_learner, gpu):
    commit_gpu_run(gpu_learner, gpu_record(gpu=gpu))
    error = gpu_failure(see={"gpu": "lesson.md#choose-a-gpu"})
    assert "isn't an NVIDIA GPU" in error.friendly and "T4 GPU" in error.friendly
    assert error.see == "lesson.md#choose-a-gpu"


def test_expect_gpu_run_checks_the_models_size_and_name(gpu_learner):
    commit_gpu_run(gpu_learner, gpu_record(model="HuggingFaceTB/SmolLM2-360M", parameters=361821120))
    assert "0.36 billion parameters" in gpu_failure().friendly
    commit_gpu_run(gpu_learner, gpu_record(parameters=7_241_732_096))
    assert "7.24 billion" in gpu_failure().friendly
    commit_gpu_run(gpu_learner)
    message = gpu_failure(models=["Qwen/Qwen3-1.7B"]).friendly
    assert "fine-tuned HuggingFaceTB/SmolLM2-1.7B, and this task uses Qwen/Qwen3-1.7B" in message


def test_expect_gpu_run_needs_a_loss_that_falls_by_windowed_means(gpu_learner):
    commit_gpu_run(gpu_learner, gpu_record(loss_log=SPIKE_LOSSES[:6]))
    assert "logged 6 loss value(s)" in gpu_failure().friendly
    flat = [1.5, 1.4, 1.6, 1.5, 1.4, 1.6, 1.5, 1.4, 1.6, 1.5, 1.4, 1.6]
    commit_gpu_run(gpu_learner, gpu_record(loss_log=flat))
    assert "didn't fall" in gpu_failure(see={"loss": "lesson.md#loss"}).friendly
    # Last below first, but the windows overlap the noise: first-vs-last would wrongly pass.
    noisy = [1.5, 1.6, 1.4, 1.5, 1.6, 1.4, 1.5, 1.6, 1.4, 1.5, 1.6, 1.3]
    commit_gpu_run(gpu_learner, gpu_record(loss_log=noisy))
    assert "didn't fall" in gpu_failure().friendly


def test_expect_gpu_run_needs_the_held_out_split(gpu_learner):
    ids = gpu_record()["held_out_ids"]
    commit_gpu_run(gpu_learner, gpu_record(held_out_ids=ids[:64]))
    message = gpu_failure(see={"held_out": "lesson.md#held-out"}).friendly
    assert "23 held-out questions are missing" in message
    from course.embeddings import load_finetune_questions

    trained = load_finetune_questions("train")[0]["id"]
    commit_gpu_run(gpu_learner, gpu_record(held_out_ids=[*ids[1:], trained]))
    message = gpu_failure().friendly
    assert f"1 aren't held-out questions (e.g. {trained})" in message
    assert f"1 held-out questions are missing (e.g. {ids[0]})" in message
    commit_gpu_run(gpu_learner, gpu_record(held_out_ids=[*ids, ids[0]]))
    assert "some ids appear twice" in gpu_failure().friendly


def test_expect_gpu_run_needs_tuned_to_beat_base_by_the_margin(gpu_learner):
    commit_gpu_run(gpu_learner, gpu_record(tuned={"valid_json": 0.99, "lesson_accuracy": 0.18}))
    message = gpu_failure(see={"scores": "lesson.md#base-vs-tuned"}).friendly
    assert "18% of the time, against 11% for the base model" in message
    assert "at least 10 points" in message
    commit_gpu_run(gpu_learner)
    assert "at least 60 points" in gpu_failure(margin=0.6).friendly


def test_expect_gpu_run_refuses_a_record_its_notebook_never_printed(gpu_learner):
    """A record typed by hand (or from another run) doesn't match the notebook's outputs."""
    commit_gpu_run(gpu_learner, gpu_record(tuned={"valid_json": 0.99, "lesson_accuracy": 0.81}),
                   gpu_notebook())
    message = gpu_failure(see={"numbers": "lesson.md#the-record"}).friendly
    assert "never print tuned lesson_accuracy" in message and "base" not in message.split("print")[1]
    commit_gpu_run(gpu_learner, gpu_record(gpu="NVIDIA A100-SXM4-40GB"), gpu_notebook())
    assert "the GPU's name (NVIDIA A100-SXM4-40GB)" in gpu_failure().friendly
    commit_gpu_run(gpu_learner, gpu_record(train_seconds=61.0, steps=300), gpu_notebook())
    message = gpu_failure().friendly
    assert "steps, train_seconds" in message


# ---------------------------------------------------------------------------------------------
# expect_deploy_run: module 50's real deployment, from the record the learner's smoke test writes

DEPLOY_SLUG = "llm-deployment"
URL = "https://course-assistant-x1y2.onrender.com"


def deploy_record(repo: Path, **changes) -> dict:
    """What smoke.py writes after testing the service deployed from the current HEAD."""
    from datetime import datetime, timedelta, timezone

    sha = git(repo, "rev-parse", "HEAD").strip()
    when = (datetime.now(timezone.utc) + timedelta(seconds=5)).replace(microsecond=0)
    headers = {"content-type": "application/json", "rndr-id": "4a7b-c1d2",
               "x-render-origin-server": "Render"}
    record = {
        "url": URL,
        "when": when.isoformat().replace("+00:00", "Z"),
        "cold_start_seconds": 51.7,
        "version": sha,
        "health": {"status": "ok", "version": sha},
        "unauthenticated": {"status": 401, "detail": "Missing or invalid API key."},
        "ask": {"question": "How do I undo my last commit?", "status": 200,
                "answer_preview": "Run `git reset --soft HEAD~1` [git-undo#8].",
                "citations": ["git-undo#8", "git-undo#9"], "model": "gemini-3.5-flash-lite",
                "usage": {"prompt_tokens": 1180, "completion_tokens": 62, "total_tokens": 1242}},
        "requests": [
            {"method": "GET", "path": "/health", "status": 503, "seconds": 30.0, "auth": False,
             "headers": headers},
            {"method": "GET", "path": "/health", "status": 200, "seconds": 21.7, "auth": False,
             "headers": headers},
            {"method": "POST", "path": "/ask", "status": 401, "seconds": 0.08, "auth": False,
             "headers": {**headers, "www-authenticate": "Bearer"}},
            {"method": "POST", "path": "/ask", "status": 200, "seconds": 2.4, "auth": True,
             "headers": headers},
        ],
    }
    record.update(changes)
    return record


@pytest.fixture
def deploy_learner(learner):
    (learner / "work" / DEPLOY_SLUG).mkdir()
    return learner


def commit_deploy_run(repo: Path, record: dict | str) -> None:
    path = repo / "work" / DEPLOY_SLUG / "deploy_run.json"
    path.write_text(record if isinstance(record, str) else json.dumps(record, indent=2))
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "Deploy run")


def deploy_failure(**kwargs) -> FriendlyFailure:
    from course.testing import expect_deploy_run

    with pytest.raises(FriendlyFailure) as caught:
        expect_deploy_run(DEPLOY_SLUG, **kwargs)
    return caught.value


def test_corpus_chunk_ids_match_the_shared_assistants_chunker():
    import importlib.util

    from course.embeddings import load_corpus
    from course.testing import corpus_chunk_ids

    spec = importlib.util.spec_from_file_location("assistant_for_ids",
                                                  ROOT / "tests/assistant_base/assistant.py")
    assistant = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(assistant)
    ids = {c["id"] for lesson in load_corpus() for c in assistant.chunk_lesson(lesson)}
    assert corpus_chunk_ids() == ids and len(ids) == 256


def test_expect_deploy_run_passes_and_returns_the_record(deploy_learner):
    from course.testing import expect_deploy_run

    commit_deploy_run(deploy_learner, deploy_record(deploy_learner))
    record = expect_deploy_run(DEPLOY_SLUG, require_header="Rndr-Id")
    assert record["ask"]["citations"] == ["git-undo#8", "git-undo#9"]
    # Another host suffix, when a module allows one; the header check is off by default.
    other = deploy_record(deploy_learner, url="https://assistant.example.app")
    for r in other["requests"]:
        r["headers"] = {"content-type": "application/json"}
    commit_deploy_run(deploy_learner, other)
    assert expect_deploy_run(DEPLOY_SLUG, hosts=["example.app"])["url"].endswith("example.app")


def test_expect_deploy_run_names_a_missing_or_uncommitted_record(deploy_learner):
    error = deploy_failure(see="lesson.md#task-5-the-real-deployment")
    assert "There's no work/llm-deployment/deploy_run.json yet" in error.friendly
    assert "smoke.py https://" in error.friendly and error.see == "lesson.md#task-5-the-real-deployment"
    (deploy_learner / "work" / DEPLOY_SLUG / "deploy_run.json").write_text("{}")
    error = deploy_failure(see={"files": "lesson.md#commit-it"})
    assert "isn't committed yet" in error.friendly and error.see == "lesson.md#commit-it"


@pytest.mark.parametrize("change,words", [
    ("not json", "isn't a record your smoke test wrote"),
    ({"health": None}, "(missing or wrong: health)"),
    ({"requests": [{"method": "GET", "path": "/health"}]}, "each needs method, path, status"),
])
def test_expect_deploy_run_refuses_a_record_it_cant_read(deploy_learner, change, words):
    record = change if isinstance(change, str) else deploy_record(deploy_learner, **change)
    commit_deploy_run(deploy_learner, record)
    error = deploy_failure(see={"record": "lesson.md#the-record"})
    assert words in error.friendly and error.see == "lesson.md#the-record"


@pytest.mark.parametrize("url", ["http://course-assistant-x1y2.onrender.com",
                                 "https://course-assistant.example.com",
                                 "https://onrender.com.attacker.example", "http://localhost:8000"])
def test_expect_deploy_run_needs_an_https_onrender_url(deploy_learner, url):
    commit_deploy_run(deploy_learner, deploy_record(deploy_learner, url=url))
    error = deploy_failure(see={"url": "lesson.md#deploy-to-render"})
    assert "https:// address on onrender.com" in error.friendly and error.see == "lesson.md#deploy-to-render"


def test_expect_deploy_run_needs_health_a_401_and_an_answer_with_real_citations(deploy_learner):
    good = deploy_record(deploy_learner)
    asleep = deploy_record(deploy_learner, requests=[good["requests"][0], *good["requests"][2:]])
    commit_deploy_run(deploy_learner, asleep)
    error = deploy_failure(see={"health": "lesson.md#cold-starts"})
    assert "no GET /health that answered 200" in error.friendly and "3 minutes" in error.friendly
    assert error.see == "lesson.md#cold-starts"

    open_door = deploy_record(deploy_learner, unauthenticated={"status": 200})
    open_door["requests"][2]["status"] = 200
    commit_deploy_run(deploy_learner, open_door)
    error = deploy_failure(see={"auth": "lesson.md#require-a-key"})
    assert "refused with 401" in error.friendly and error.see == "lesson.md#require-a-key"

    made_up = deploy_record(deploy_learner)
    made_up["ask"]["citations"] = ["git-undo#8", "git-undo#99", "docker#1"]
    commit_deploy_run(deploy_learner, made_up)
    error = deploy_failure(see={"ask": "lesson.md#the-smoke-test"})
    assert "aren't chunks of the lessons: git-undo#99, docker#1" in error.friendly
    no_answer = deploy_record(deploy_learner)
    no_answer["requests"][3]["status"] = 502
    commit_deploy_run(deploy_learner, no_answer)
    assert "answered 200 with citations" in deploy_failure().friendly


def test_expect_deploy_run_needs_the_deployed_commit_in_the_learners_history(deploy_learner):
    commit_deploy_run(deploy_learner, deploy_record(deploy_learner, version="dev",
                                                    health={"status": "ok", "version": "dev"}))
    error = deploy_failure(see={"version": "lesson.md#which-commit"})
    assert "It says 'dev'" in error.friendly and "RENDER_GIT_COMMIT" in error.friendly
    assert error.see == "lesson.md#which-commit"

    stranger = "0123456789abcdef0123456789abcdef01234567"
    commit_deploy_run(deploy_learner, deploy_record(deploy_learner, version=stranger,
                                                    health={"status": "ok", "version": stranger}))
    assert "isn't a commit in your history" in deploy_failure().friendly

    git(deploy_learner, "switch", "-q", "-c", "elsewhere")
    git(deploy_learner, "commit", "-q", "--allow-empty", "-m", "Not on main")
    elsewhere = deploy_record(deploy_learner)
    git(deploy_learner, "switch", "-q", "-")
    commit_deploy_run(deploy_learner, elsewhere)
    assert "isn't a commit in your history" in deploy_failure().friendly

    mismatch = deploy_record(deploy_learner)
    mismatch["version"] = "dev"
    commit_deploy_run(deploy_learner, mismatch)
    assert "isn't the version /health reported" in deploy_failure().friendly


def test_expect_deploy_run_refuses_a_record_older_than_its_commit(deploy_learner):
    commit_deploy_run(deploy_learner, deploy_record(deploy_learner, when="2026-01-01T00:00:00Z"))
    error = deploy_failure(see={"time": "lesson.md#the-record"})
    assert "before commit" in error.friendly and error.see == "lesson.md#the-record"
    commit_deploy_run(deploy_learner, deploy_record(deploy_learner, when="2099-01-01T10:00:00"))
    assert "isn't a time with its timezone" in deploy_failure().friendly
    commit_deploy_run(deploy_learner, deploy_record(deploy_learner, when="2099-01-01T10:00:00Z"))
    assert "after the record was committed" in deploy_failure().friendly


def test_expect_deploy_run_cross_checks_the_record(deploy_learner):
    commit_deploy_run(deploy_learner, deploy_record(deploy_learner, cold_start_seconds=3.0))
    error = deploy_failure(see={"record": "lesson.md#the-record"})
    assert "shorter than the /health requests before the first 200 took (51.7 s)" in error.friendly
    no_answer = deploy_record(deploy_learner)
    no_answer["ask"]["status"] = 502
    commit_deploy_run(deploy_learner, no_answer)
    assert "answered 200 with citations" in deploy_failure().friendly


def test_expect_deploy_run_can_require_renders_header(deploy_learner):
    record = deploy_record(deploy_learner)
    for r in record["requests"]:
        r["headers"] = {"content-type": "application/json"}
    commit_deploy_run(deploy_learner, record)
    error = deploy_failure(require_header="rndr-id", see={"header": "lesson.md#is-it-render"})
    assert "rndr-id header that Render adds" in error.friendly and error.see == "lesson.md#is-it-render"


def test_a_burst_of_new_connections_isnt_reset():
    """Eight clients connecting at once overflowed the default listen backlog of 5 on a Mac
    (module 49's benchmark, 15 resets in 60 rounds), so the server asks for more."""
    from course import live
    assert live.LiveProxy.request_queue_size >= 64
