"""`uv run course live <slug>`: run a learner's LLM code against a real model, and record it.

Checks grade the code itself on the fake model (course.fake_llm). Each LLM module also has one
required task that runs the learner's code for real, with their own key:

1. read LLM_BASE_URL, LLM_API_KEY and LLM_MODEL from .env at the repo root, and refuse kindly
   if one is missing, if the key is the course's practice key, or if the URL is the fake (or if
   a variable the module lists in `live_needs`, such as LLM_EMBED_MODEL, is missing). Every
   other LLM_* variable in that .env goes to the program as well;
2. start a local recording proxy that forwards every request to LLM_BASE_URL, headers and all,
   and passes streamed replies (server-sent events) through as they arrive;
3. run the module's `live` command (from curriculum.toml) with LLM_BASE_URL set to the proxy;
4. write work/<slug>/live_run.json, which the learner commits and
   course.testing.expect_live_run() checks.

The record holds what came BACK (status, model, id, finish reason, usage, a short preview of the
reply, timing), never headers, keys, query strings or request bodies (only the message count).
A reply carrying the fake's X-Course-Fake header marks the run as fake, and it is refused.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import shlex
import ssl
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from course.fake_llm import FAKE_HEADER, PORT as FAKE_PORT, TEST_KEY

VARIABLES = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
RECORD_NAME = "live_run.json"
PREVIEW = 600  # enough for a provider's whole error, like Gemini's quota message
# How long the proxy waits for the real model. Above LLM_TIMEOUT=600, the most a CPU model needs.
UPSTREAM_TIMEOUT = 900
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1", "0.0.0.0"}
# Hop-by-hop headers belong to one connection, so a proxy doesn't forward them.
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer",
       "transfer-encoding", "upgrade", "host", "content-length", "accept-encoding"}
OLLAMA_HINT = ("No key? Run a local model with Ollama instead: LLM_BASE_URL=http://localhost:11434/v1, "
               "any non-empty LLM_API_KEY (for example ollama), and LLM_MODEL set to a model you "
               "pulled (for example llama3.2:3b, after `ollama pull llama3.2:3b`).")
# For a variable a module lists in live_needs: the model to set it to on Ollama (and pull).
OLLAMA_NEEDS = {"LLM_EMBED_MODEL": "nomic-embed-text"}


def needs_hint(needs: tuple[str, ...] | list[str] = ()) -> str:
    """A sentence naming the variables a module's live run needs besides the usual three (its
    live_needs), with the Ollama value for those OLLAMA_NEEDS knows. Empty when there are none."""
    extra = [name for name in needs if name not in VARIABLES]
    if not extra:
        return ""
    ollama = [f"{name}={OLLAMA_NEEDS[name]}, after `ollama pull {OLLAMA_NEEDS[name]}`"
              for name in extra if name in OLLAMA_NEEDS]
    return (f" This module's live run also needs {' and '.join(extra)} in that .env: the lesson's "
            "task gives the value for each provider"
            + (f" (on Ollama, {'; '.join(ollama)})" if ollama else "") + ".")


def ollama_hint(needs: tuple[str, ...] | list[str] = ()) -> str:
    """OLLAMA_HINT, plus what this module's live_needs need on Ollama."""
    return OLLAMA_HINT + needs_hint(needs)


class LiveError(Exception):
    """A reason not to run, written for the learner."""


# ---------------------------------------------------------------------------------------------
# .env and the refusals


def read_env(root: Path, needs: tuple[str, ...] | list[str] = ()) -> dict[str, str]:
    """LLM_BASE_URL, LLM_API_KEY and LLM_MODEL from <root>/.env, checked. `needs`, the module's
    live_needs, only adds their names to the refusals (check_needs() checks them)."""
    path = root / ".env"
    if not path.is_file():
        raise LiveError(
            "There's no .env file at the top of your course folder, so I don't know which real "
            "model to use. Create .env there (Git ignores it) with three lines:\n"
            "  LLM_BASE_URL=<your provider's OpenAI-compatible base URL>\n"
            "  LLM_API_KEY=<your own key>\n"
            "  LLM_MODEL=<a model name from your provider>\n"
            "The task in the lesson shows the values for Gemini and OpenRouter. "
            + ollama_hint(needs))
    try:
        from dotenv import dotenv_values
    except ImportError:
        raise LiveError("python-dotenv isn't installed. In the course folder, run `uv sync`, "
                        "then try again.") from None
    values = {k: (v or "").strip() for k, v in dotenv_values(path).items()}
    missing = [name for name in VARIABLES if not values.get(name)]
    if missing:
        raise LiveError(
            f"Your .env file has no value for {', '.join(missing)}. It needs all three: "
            "LLM_BASE_URL, LLM_API_KEY and LLM_MODEL, one per line, like LLM_MODEL=<name> "
            "(no spaces around the =, no quotes needed)." + needs_hint(needs))
    if values["LLM_API_KEY"] == TEST_KEY:
        raise LiveError(
            f"LLM_API_KEY in your .env is {TEST_KEY}, the course's practice key. It only works "
            "with the fake model, and a live run needs a real one. Put your own key from your "
            "provider in .env. " + ollama_hint(needs))
    url = urlsplit(values["LLM_BASE_URL"])
    if url.scheme not in ("http", "https") or not url.hostname:
        raise LiveError(
            f"LLM_BASE_URL in your .env is {values['LLM_BASE_URL']!r}, which isn't a web address. "
            "It should start with https:// (or http://localhost:11434/v1 for Ollama).")
    if url.hostname in LOCAL_HOSTS and (url.port or 80) == FAKE_PORT:
        raise LiveError(
            f"LLM_BASE_URL in your .env points at the course's fake model "
            f"({values['LLM_BASE_URL']}). A live run needs a real model: use your provider's base "
            "URL from the lesson. " + ollama_hint(needs))
    # Every other LLM_* variable with a value goes to the program too (LLM_EMBED_MODEL, say),
    # so it beats the module's own .env, which load_dotenv() never lets override a set variable.
    others = {name: value for name, value in values.items()
              if name.startswith("LLM_") and name not in VARIABLES and value}
    return {**{name: values[name] for name in VARIABLES}, **others}


# What to tell a learner whose .env lacks a variable a module's live run needs (live_needs).
NEEDS_HELP = {
    "LLM_EMBED_MODEL": (
        "the embedding model to use, from the same provider as LLM_BASE_URL. Values that work: "
        "on Gemini, LLM_EMBED_MODEL=gemini-embedding-001 (free tier); on Ollama, "
        "LLM_EMBED_MODEL=nomic-embed-text, after `ollama pull nomic-embed-text`; on OpenRouter, "
        "one of its free embedding models (their names end in :free, e.g. "
        "nvidia/nemotron-3.5-embed-1b:free; check openrouter.ai/models for which are free today)."),
}


def check_needs(env_values: dict[str, str], needs: tuple[str, ...] | list[str]) -> None:
    """Refuse kindly when the root .env lacks a variable this module's live run needs."""
    missing = [name for name in needs if not env_values.get(name)]
    if missing:
        lines = [f"  {name}: {NEEDS_HELP.get(name, 'see the lesson for its value.')}"
                 for name in missing]
        raise LiveError(
            f"This module's live run also needs {', '.join(missing)} in the .env at the top of "
            "your course folder (next to curriculum.toml), one per line, like NAME=value:\n"
            + "\n".join(lines))


def upstream_host(base_url: str) -> str:
    """The provider's host (with its port, if one is given): never any user:password@ part."""
    netloc = urlsplit(base_url).netloc
    return netloc.rsplit("@", 1)[-1]


# ---------------------------------------------------------------------------------------------
# Reading replies: what goes in the record


def _scrub(text: str, secrets: list[str]) -> str:
    from course.testing import KEY_PATTERNS

    for secret in secrets:
        if secret:
            text = text.replace(secret, "***")
    for _, pattern in KEY_PATTERNS:
        text = pattern.sub("***", text)
    return text


def _tool_text(name: str | None, args: object) -> str:
    if not isinstance(args, str):
        args = json.dumps(args)
    return f"{name}({args})"


def summarise_json(data: object) -> dict:
    """model, response_id, finish_reason, usage and reply text from a non-streamed reply."""
    out = {"model": None, "response_id": None, "finish_reason": None, "usage": None, "text": ""}
    if isinstance(data, list) and data and isinstance(data[0], dict):  # some APIs wrap errors in a list
        data = data[0]
    if not isinstance(data, dict):
        return out
    out["model"], out["response_id"], out["usage"] = data.get("model"), data.get("id"), data.get("usage")
    items = data.get("data")
    if isinstance(items, list) and items and all(isinstance(i, dict) and "embedding" in i
                                                 for i in items):  # embeddings: never the vectors
        first = items[0]["embedding"]
        size = (f"{len(first)} numbers" if isinstance(first, list)
                else "base64-encoded numbers" if isinstance(first, str) else "numbers")
        out["text"] = f"{len(items)} vector{'s' if len(items) != 1 else ''} of {size}"
        return out
    choices = data.get("choices")
    if isinstance(choices, list) and choices and isinstance(choices[0], dict):  # OpenAI-style
        choice = choices[0]
        out["finish_reason"] = choice.get("finish_reason")
        msg = choice.get("message") or {}
        parts = [msg.get("content") or "", msg.get("refusal") or ""]
        for call in msg.get("tool_calls") or []:
            fn = (call or {}).get("function") or {}
            parts.append(_tool_text(fn.get("name"), fn.get("arguments", "")))
        out["text"] = " ".join(p for p in parts if p)
    elif data.get("type") == "message":  # Anthropic-style
        out["finish_reason"] = data.get("stop_reason")
        parts = []
        for block in data.get("content") or []:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
            elif isinstance(block, dict) and block.get("type") == "tool_use":
                parts.append(_tool_text(block.get("name"), block.get("input", {})))
        out["text"] = " ".join(p for p in parts if p)
    elif isinstance(data.get("error"), dict):
        out["text"] = f"error: {data['error'].get('message', '')}"
    elif isinstance(data.get("error"), str):
        out["text"] = f"error: {data['error']}"
    return out


class StreamReader:
    """Builds the same summary from server-sent events, chunk by chunk, as they pass through."""

    def __init__(self):
        self.buffer = ""
        self.summary = {"model": None, "response_id": None, "finish_reason": None, "usage": None,
                        "text": ""}
        self.tools: dict[int, list] = {}
        self.text: list[str] = []

    def feed(self, data: bytes) -> None:
        self.buffer += data.decode("utf-8", "replace")
        while "\n" in self.buffer:
            line, self.buffer = self.buffer.split("\n", 1)
            line = line.rstrip("\r")
            if line.startswith("data:"):
                self._event(line[5:].strip())

    def _event(self, payload: str) -> None:
        if not payload or payload == "[DONE]":
            return
        try:
            event = json.loads(payload)
        except json.JSONDecodeError:
            return
        if not isinstance(event, dict):
            return
        s = self.summary
        if event.get("object") == "chat.completion.chunk" or "choices" in event:  # OpenAI-style
            s["model"] = event.get("model") or s["model"]
            s["response_id"] = event.get("id") or s["response_id"]
            if event.get("usage"):
                s["usage"] = event["usage"]
            for choice in event.get("choices") or []:
                delta = choice.get("delta") or {}
                for key in ("content", "refusal"):
                    if delta.get(key):
                        self.text.append(delta[key])
                for call in delta.get("tool_calls") or []:
                    slot = self.tools.setdefault(call.get("index", 0), [None, ""])
                    fn = call.get("function") or {}
                    slot[0] = fn.get("name") or slot[0]
                    slot[1] += fn.get("arguments") or ""
                if choice.get("finish_reason"):
                    s["finish_reason"] = choice["finish_reason"]
            return
        kind = event.get("type")  # Anthropic-style events
        if kind == "message_start":
            msg = event.get("message") or {}
            s["model"], s["response_id"] = msg.get("model"), msg.get("id")
            s["usage"] = dict(msg.get("usage") or {})
        elif kind == "content_block_start":
            block = event.get("content_block") or {}
            if block.get("type") == "tool_use":
                self.tools[event.get("index", 0)] = [block.get("name"), ""]
        elif kind == "content_block_delta":
            delta = event.get("delta") or {}
            if delta.get("type") == "text_delta":
                self.text.append(delta.get("text", ""))
            elif delta.get("type") == "input_json_delta":
                self.tools.setdefault(event.get("index", 0), [None, ""])[1] += delta.get("partial_json", "")
        elif kind == "message_delta":
            s["finish_reason"] = (event.get("delta") or {}).get("stop_reason") or s["finish_reason"]
            if event.get("usage"):
                s["usage"] = {**(s["usage"] or {}), **event["usage"]}

    def result(self) -> dict:
        parts = ["".join(self.text)] + [_tool_text(n, a) for _, (n, a) in sorted(self.tools.items())]
        self.summary["text"] = " ".join(p for p in parts if p)
        return self.summary


# ---------------------------------------------------------------------------------------------
# The recording proxy


class _ProxyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = UPSTREAM_TIMEOUT
    server: "LiveProxy"

    def do_GET(self):
        self._forward()

    def do_POST(self):
        self._forward()

    def do_PUT(self):
        self._forward()

    def do_DELETE(self):
        self._forward()

    def _forward(self) -> None:
        proxy = self.server
        with proxy.lock:
            proxy.requests += 1  # counted on arrival: a request may never get an answer
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length > 0 else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
        headers["Accept-Encoding"] = "identity"  # so the reply can be read for the record
        call = {"path": proxy.upstream_path(self.path).split("?", 1)[0], "status": None, "model": None,
                "response_id": None, "finish_reason": None, "usage": None, "reply_preview": None,
                "seconds": None, "message_count": _message_count(body)}
        started = time.monotonic()
        try:
            conn = proxy.connect()
            conn.request(self.command, proxy.upstream_path(self.path), body=body, headers=headers)
            resp = conn.getresponse()
        except (OSError, http.client.HTTPException) as err:
            call["status"], call["seconds"] = 502, round(time.monotonic() - started, 3)
            call["reply_preview"] = _scrub(f"couldn't reach {proxy.host}: {err}", proxy.secrets)
            proxy.add(call)
            return self._reply_error(502, f"course live couldn't reach {proxy.host}: {err}")
        if resp.getheader(FAKE_HEADER):
            proxy.fake = True
        call["status"] = resp.status
        recorded = []

        def record(summary: dict) -> None:
            if recorded:
                return
            recorded.append(True)
            call["seconds"] = round(time.monotonic() - started, 3)
            for key in ("model", "response_id", "finish_reason", "usage"):
                call[key] = summary[key]
            call["reply_preview"] = _scrub(summary["text"], proxy.secrets)[:PREVIEW] or None
            proxy.add(call)

        streaming = "text/event-stream" in (resp.getheader("Content-Type") or "")
        try:
            self.send_response_only(resp.status, resp.reason)
            for name, value in resp.getheaders():
                if name.lower() not in HOP and name.lower() != "content-encoding":
                    self.send_header(name, value)
            if streaming:
                reader = StreamReader()
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                for line in iter(resp.readline, b""):
                    reader.feed(line)
                    self.wfile.write(f"{len(line):x}\r\n".encode() + line + b"\r\n")
                    self.wfile.flush()
                # Record the call before the last chunk: once the program has its whole reply it
                # may exit, and `course live` saves the record as soon as it does.
                record(reader.result())
                self.wfile.write(b"0\r\n\r\n")
            else:
                data = resp.read()
                try:
                    summary = summarise_json(json.loads(data))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    summary = summarise_json(None)
                    summary["text"] = data[:PREVIEW].decode("utf-8", "replace")
                record(summary)  # before the reply goes out, for the same reason
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        except OSError:
            self.close_connection = True
            record(summarise_json(None))
        finally:
            conn.close()

    def _reply_error(self, status: int, message: str) -> None:
        body = json.dumps({"error": {"message": message, "type": "proxy_error", "param": None,
                                     "code": None}}).encode()
        self.send_response_only(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


def _message_count(body: bytes | None) -> int | None:
    try:
        data = json.loads(body) if body else None
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    messages = data.get("messages") if isinstance(data, dict) else None
    return len(messages) if isinstance(messages, list) else None


class LiveProxy(ThreadingHTTPServer):
    """Forwards everything to `base_url`'s host and notes what comes back in `calls`."""

    daemon_threads = True
    request_queue_size = 64  # the default, 5, resets a burst of new connections (a benchmark's)

    def __init__(self, base_url: str, secrets: list[str] | None = None):
        super().__init__(("127.0.0.1", 0), _ProxyHandler)
        url = urlsplit(base_url)
        self.scheme, self.host = url.scheme, upstream_host(base_url)
        self.hostname, self.port = url.hostname, url.port
        self.base_path = url.path
        self.secrets = [s for s in (secrets or []) if s]
        self.calls: list[dict] = []
        self.requests = 0  # every request the program sent, answered or not
        self.fake = False
        self.lock = threading.Lock()

    @property
    def base_url(self) -> str:
        """LLM_BASE_URL for the learner's program: this proxy, with the provider's path kept."""
        return f"http://127.0.0.1:{self.server_address[1]}{self.base_path}"

    def upstream_path(self, path: str) -> str:
        """The path to ask the provider for. Repeated slashes are folded into one: a base URL
        written with a trailing slash (Gemini's docs give one) plus "/chat/completions" makes
        "//chat/completions", which some providers answer with 404."""
        path = path if path.startswith("/") else "/" + path
        head, sep, query = path.partition("?")
        return re.sub(r"/{2,}", "/", head) + sep + query

    def connect(self) -> http.client.HTTPConnection:
        if self.scheme == "https":
            return http.client.HTTPSConnection(self.hostname, self.port,
                                               context=ssl.create_default_context(), timeout=UPSTREAM_TIMEOUT)
        return http.client.HTTPConnection(self.hostname, self.port, timeout=UPSTREAM_TIMEOUT)

    def add(self, call: dict) -> None:
        with self.lock:
            self.calls.append(call)

    def handle_error(self, request, client_address):
        pass


def start_proxy(base_url: str, secrets: list[str] | None = None) -> LiveProxy:
    proxy = LiveProxy(base_url, secrets)
    thread = threading.Thread(target=proxy.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    proxy.thread = thread
    return proxy


# ---------------------------------------------------------------------------------------------
# The command


def make_record(slug: str, base_url: str, calls: list[dict]) -> dict:
    when = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    return {"slug": slug, "when": when, "upstream_host": upstream_host(base_url), "calls": calls}


def summary_line(record: dict) -> str:
    calls = record["calls"]
    ok = [c for c in calls if c["status"] == 200]
    models = sorted({c["model"] for c in ok if c.get("model")})
    totals = {"in": 0, "out": 0, "reasoning": 0}
    for c in ok:
        usage = c.get("usage") or {}
        totals["in"] += usage.get("prompt_tokens") or usage.get("input_tokens") or 0
        totals["out"] += usage.get("completion_tokens") or usage.get("output_tokens") or 0
        details = usage.get("completion_tokens_details") or {}
        totals["reasoning"] += details.get("reasoning_tokens") or 0
    failed = len(calls) - len(ok)
    # Some providers send no usage at all (Gemini's embeddings): say so, rather than "0 in".
    tokens = (f"{totals['in']} in, {totals['out']} out"
              + (f" ({totals['reasoning']} of them reasoning)" if totals["reasoning"] else "")
              if any(c.get("usage") for c in ok) else "not reported by the provider")
    return (f"{len(calls)} call(s) to {record['upstream_host']}"
            + (f", {failed} of them failed" if failed else "")
            + f". Model: {', '.join(models) or 'none reported'}. Tokens: {tokens}.")


def run(work_root: Path, slug: str, live_command: str | None,
        needs: tuple[str, ...] | list[str] = ()) -> int:
    """`uv run course live <slug>`. Returns the exit code. `needs`: the module's live_needs."""
    out = work_root / "work" / slug
    if not live_command:
        print(f"Module '{slug}' has no live run.", file=sys.stderr)
        return 1
    if not out.is_dir():
        print(f"You haven't started {slug} yet. Run `uv run course start {slug}` first.",
              file=sys.stderr)
        return 1
    try:
        env_values = read_env(work_root, needs)
        check_needs(env_values, needs)
    except LiveError as err:
        print(str(err), file=sys.stderr)
        return 1
    proxy = start_proxy(env_values["LLM_BASE_URL"], secrets=[env_values["LLM_API_KEY"]])
    env = {**os.environ, **env_values, "LLM_BASE_URL": proxy.base_url}
    print(f"Running `{live_command}` against {upstream_host(env_values['LLM_BASE_URL'])} "
          f"(model {env_values['LLM_MODEL']}"
          + (f", embedding model {env_values['LLM_EMBED_MODEL']}"
             if env_values.get("LLM_EMBED_MODEL") else "")
          + "), with your key from .env.\n", flush=True)
    try:
        result = subprocess.run(shlex.split(live_command), cwd=work_root, env=env)
        code = result.returncode
    except FileNotFoundError as err:
        print(f"I couldn't run `{live_command}`: {err}", file=sys.stderr)
        code = 127
    except KeyboardInterrupt:
        code = 130
    finally:
        proxy.shutdown()
        proxy.server_close()
    calls = list(proxy.calls)
    print()
    if proxy.fake:
        print("That run talked to the course's fake model, not a real one, so it doesn't count "
              "and I didn't save it. Point LLM_BASE_URL in .env at your provider (or at Ollama), "
              "then run this again.", file=sys.stderr)
        return 1
    if not calls and proxy.requests:
        print(f"Your program sent {proxy.requests} request(s) to the model, but it stopped before "
              "any answer came back, so there's nothing to save. Most often the request timed "
              "out: a local model (Ollama) loads into memory on its first request, which can take "
              "minutes on a CPU. Run this again: by then it has usually finished loading, and it "
              "stays loaded for a few minutes. Otherwise, read the error your program printed "
              "above.", file=sys.stderr)
        return 1
    if not calls:
        print("Your program didn't call the model, so there's nothing to save. Check that it "
              "reads LLM_BASE_URL from the environment (os.environ[\"LLM_BASE_URL\"]) instead of "
              "a URL written into the code.", file=sys.stderr)
        return 1
    record = make_record(slug, env_values["LLM_BASE_URL"], calls)
    rel = f"work/{slug}/{RECORD_NAME}"
    statuses = sorted({c["status"] for c in calls if c["status"] != 200})
    succeeded = any(c["status"] == 200 for c in calls)
    if not succeeded and _had_success(out / RECORD_NAME):
        print(summary_line(record))
        print(f"No call succeeded this time (status {', '.join(map(str, statuses))}), so I kept "
              f"your earlier {rel}, which did. " + _status_hint(statuses, calls), file=sys.stderr)
        return 1
    (out / RECORD_NAME).write_text(json.dumps(record, indent=2) + "\n")
    print(summary_line(record))
    if not succeeded:
        print(f"Saved {rel}, but no call succeeded (status {', '.join(map(str, statuses))}). "
              + _status_hint(statuses, calls), file=sys.stderr)
        return 1
    if statuses:
        print(f"Some calls failed (status {', '.join(map(str, statuses))}). " + _status_hint(statuses, calls))
    if code != 0 and 429 in statuses:
        print(f"Saved {rel}, but your program stopped on a rate limit (429), so the run isn't "
              "finished: don't commit this record. " + _status_hint(statuses, calls),
              file=sys.stderr)
        return 1
    if code != 0:
        print(f"Saved {rel}, but your program exited with an error (code {code}). Real models "
              "misbehave sometimes: if the error came from the model's reply rather than your "
              "code, the record may still count, so commit it and run `uv run course check "
              f"{slug}`. Otherwise fix your code and run this again.", file=sys.stderr)
        return 1
    print(f"Saved {rel}. Commit it: git add {rel} && git commit -m \"Live run of {slug}\"")
    return 0


def _had_success(path: Path) -> bool:
    """Whether an existing record has a call that got a 200, so a failed run shouldn't replace it."""
    try:
        calls = json.loads(path.read_text()).get("calls") or []
    except (OSError, ValueError, AttributeError):
        return False
    return any(isinstance(c, dict) and c.get("status") == 200 for c in calls)


def _status_hint(statuses: list[int], calls=()) -> str:
    """One line on what the failed statuses mean. `calls` are the record's, whose reply_preview
    holds the provider's own error (it says whether a 429 was a per-minute or a daily limit)."""
    if 502 in statuses:
        return ("502 means course live couldn't reach your provider: check LLM_BASE_URL in .env. "
                "For Ollama, it must be running (ollama serve) on the machine your code runs on.")
    if 402 in statuses:
        return ("402 means the provider wants payment: the key's project is on a paid plan with no "
                "credit left. Make a key in a project on the free tier (in Google AI Studio, a new "
                "project with no billing), or use OpenRouter's free models or Ollama.")
    if 400 in statuses:
        return ("400 means the provider refused the request: its message is in reply_preview in "
                "the saved record. Some providers (Gemini) also answer a wrong key with 400.")
    if 401 in statuses or 403 in statuses:
        return "401/403 means the provider refused your key: check LLM_API_KEY in .env."
    if 404 in statuses:
        return "404 usually means a wrong LLM_BASE_URL or LLM_MODEL: check both against the lesson."
    if 429 in statuses:
        said = " ".join(str(c.get("reply_preview") or "") for c in calls).lower()
        if "per day" in said or "perday" in said or "daily" in said:
            return ("429 here is a DAILY limit (the provider's message in reply_preview says so): "
                    "waiting a minute won't help. Run this again tomorrow, after the limit resets. "
                    "Embeddings already made are cached, so the next run makes fewer requests.")
        return ("429 means a rate limit: free tiers allow only a few calls a minute (Gemini's "
                "counts each embedded text as one). Wait a minute, then retry. If the provider's "
                "message in reply_preview says \"per day\", wait until tomorrow instead.")
    return "Read the error your program printed above."

