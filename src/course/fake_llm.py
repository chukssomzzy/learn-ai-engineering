"""The course's fake model server: a pretend LLM provider on 127.0.0.1, for the LLM track.

Checks grade learners' code against it, free and offline, and learners can run it themselves:

    uv run course fake-llm <slug>          # serves modules/<slug>/fake_llm.json on port 8100
    uv run course fake-llm <slug> --background   # the same, detached; returns once it answers (CI)
    uv run course fake-llm --stop          # stops the one --background started

It answers like a real provider, from a per-module JSON "script" (format in docs/AUTHORING.md,
section "LLM modules: the fake model server"):

    POST /v1/chat/completions   OpenAI-compatible chat completions (stream: true gives SSE chunks)
    GET  /v1/models             the models in the script (GET /v1/models/<id> for one)
    POST /v1/messages           Anthropic-style Messages API, for the adapter task (no streaming)
    POST /v1/embeddings         OpenAI-compatible embeddings: real vectors from the course's model
                                (course.embeddings, BAAI/bge-small-en-v1.5, 384 numbers)
    GET  /api/tags, POST /api/show   Ollama's own API, for module 40: the script's ollama_models
    GET  /health, GET /props    llama.cpp's own server, for module 49, when the script says
                                "server": "llama.cpp" (chat replies then carry its `timings`)

Embeddings can be scripted too: a rule with "when": {"api": "embeddings"} delays them or makes
them fail (modules 45 and 46). Chat messages may carry image and audio content parts (module 44); they are checked as a
provider would (check_content_parts) and recorded, and rules can match on them.

Standard library only. Course-owned: modules never copy it into starter/, so it can't go stale.

Wire shapes, checked on 2026-12-11 against the providers' own docs:

- OpenAI Chat Completions: https://developers.openai.com/api/reference/resources/chat
  (markdown copy: .../resources/chat.md). Confirmed there, verbatim: the chat.completion object
  (message.content/refusal/annotations/tool_calls, finish_reason stop|length|tool_calls|
  content_filter, usage with prompt_tokens_details.cached_tokens and
  completion_tokens_details.reasoning_tokens), the tool-call reply example (content null,
  finish_reason "tool_calls", arguments as a JSON *string*), the streaming example
  ("data: {chunk}" events, a last chunk with an empty delta and the finish_reason, then
  "data: [DONE]"), and stream_options.include_usage (one more chunk with "choices": [] and the
  usage, before [DONE]; usage is null on the other chunks).
- Streaming chunks: https://developers.openai.com/api/reference/resources/chat/subresources/
  completions/streaming-events (delta.tool_calls[] has index, optional id, type, function).
  NOT shown verbatim in current docs: the order of tool-call deltas. We send what OpenAI's
  Assistants stream example in https://github.com/openai/openai-openapi shows: the first delta
  for each index carries id, type, function.name and arguments "", later ones only
  index + function.arguments fragments.
- Refusals: the reference types message.refusal as "string or null". Current docs don't show a
  Chat Completions refusal in full; we send content null, refusal "<text>", finish_reason "stop".
- Errors: the ErrorResponse schema in https://github.com/openai/openai-openapi (openapi.yaml):
  {"error": {"message", "type", "param", "code"}}. From
  https://developers.openai.com/api/docs/guides/error-codes (.md): Retry-After on 429 and 503;
  400 invalid_request_error; 429 rate_limit_error; 503 service_unavailable_error with code
  server_is_overloaded; the messages "Incorrect API key provided" (401) and "The server had an
  error while processing your request" (500). NOT documented, so ours: the 401 and 500 types
  (invalid_request_error / invalid_api_key, server_error), and the wording of every validation
  error (missing fields, tool-call pairing, strict schemas, tool_result pairing, unknown URL,
  model_not_found), modelled on what the real APIs are known to say.
- Models: https://developers.openai.com/api/reference/resources/models/methods/list
  ({"object": "list", "data": [{"id", "object": "model", "created", "owned_by"}]}).
- Anthropic Messages: https://platform.claude.com/docs/en/build-with-claude/working-with-messages
  (verbatim response JSON: id, type "message", role, content blocks, model, stop_reason,
  stop_sequence, usage.input_tokens/output_tokens; headers x-api-key,
  anthropic-version: 2026-10-21, content-type),
  .../build-with-claude/handling-stop-reasons (stop_reason values),
  .../build-with-claude/refusals-and-fallback (refusal: content [], stop_reason "refusal",
  stop_details {type, category, explanation}), .../agents-and-tools/tool-use/overview
  (tool_use block {type, id, name, input}; tool_result {type, tool_use_id, content}),
  .../api/errors ({"type": "error", "error": {"type", "message"}, "request_id"}; 400
  invalid_request_error, 401 authentication_error, 403 permission_error, 404 not_found_error,
  413 request_too_large, 429 rate_limit_error, 500 api_error, 529 overloaded_error).
"""

from __future__ import annotations

import base64
import binascii
import itertools
import json
import math
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

PORT = 8100
DEFAULT_MODEL = "course-model"
# The key the course's docs and lessons use. Deliberately unlike any real provider's key, so
# GitHub's secret scanning and push protection never mistake it for one.
TEST_KEY = "course-test-key"
READY = "Ready:"  # the CLI's ready line starts with this, then the base URL
# Sent on every reply, so `course live` can tell the fake from a real provider.
FAKE_HEADER = "X-Course-Fake"
MAX_DELAY = 30.0

# ---------------------------------------------------------------------------------------------
# The script: loading and checking it


class ScriptError(ValueError):
    """A fake_llm.json that the server can't use. The message names the file and the rule."""


TOP_KEYS = {"model", "models", "api_keys", "rules", "default", "description", "embedding_models",
            "prompt_cache", "ollama_models", "server", "slots", "model_path", "ctx_size", "loading"}
# Module 49: "server": "llama.cpp" makes the fake answer like llama.cpp's own server (llama-server)
# as well: chat completions carry its `timings`, GET /health and GET /props answer, and "slots"
# (its --parallel) caps how many requests generate at once. These keys need that mode.
LLAMA_CPP = "llama.cpp"
LLAMA_ONLY_KEYS = ("slots", "model_path", "ctx_size", "loading")
# Embedding rules ("when": {"api": "embeddings", ...}) match on these only, and their replies
# hold only these: an error, a delay, or both (with neither, the vectors come back as usual).
EMBEDDING_WHEN_KEYS = {"api", "model", "call"}
EMBEDDING_REPLY_KEYS = {"error", "delay"}
PROMPT_CACHE_KEYS = {"min_tokens", "block"}
# Module 40: the models Ollama's own API (GET /api/tags, POST /api/show) lists. Shapes from
# https://docs.ollama.com/api/tags and https://docs.ollama.com/api-reference/show-model-details.
OLLAMA_REQUIRED = {"name", "size", "parameter_size", "quantization_level"}
OLLAMA_KEYS = OLLAMA_REQUIRED | {"digest", "format", "family", "families", "parameter_count",
                                 "context_length", "modified_at", "template", "parameters",
                                 "license", "capabilities"}
# GGUF's general.file_type number for each quantisation (llama.cpp's LLAMA_FTYPE_MOSTLY_*).
GGUF_FILE_TYPES = {"F32": 0, "F16": 1, "Q4_0": 2, "Q4_1": 3, "Q8_0": 7, "Q5_0": 8, "Q5_1": 9,
                   "Q2_K": 10, "Q3_K_S": 11, "Q3_K_M": 12, "Q3_K_L": 13, "Q4_K_S": 14,
                   "Q4_K_M": 15, "Q5_K_S": 16, "Q5_K_M": 17, "Q6_K": 18, "BF16": 32}
# Module 44: what a chat message's content parts may carry. The image types and audio formats
# Gemini documents (https://ai.google.dev/gemini-api/docs/image-understanding#supported-formats,
# .../docs/audio#supported-formats); its OpenAI-compatible endpoint takes images as base64 data
# URLs and audio as input_audio {data, format} (https://ai.google.dev/gemini-api/docs/openai).
IMAGE_TYPES = ("image/png", "image/jpeg", "image/webp", "image/heic", "image/heif")
AUDIO_FORMATS = ("wav", "mp3", "aiff", "aac", "ogg", "flac")
PART_TYPES = {"user": ("text", "image_url", "input_audio"), "system": ("text",),
              "developer": ("text",), "assistant": ("text", "refusal"), "tool": ("text",)}
# OpenAI's limit on inputs in one embeddings request (its API reference: "must not exceed ... 2048").
MAX_EMBEDDING_INPUTS = 2048
RULE_KEYS = {"name", "when", "reply", "replies"}
WHEN_KEYS = {
    "api", "model", "last_user", "last_user_regex", "system", "has_system", "any_message",
    "has_tools", "tool", "has_response_format", "response_format_type", "stream", "last_role",
    "message_count", "min_messages", "call", "params", "has_image", "has_audio",
}
REPLY_KINDS = ("text", "json", "tool_calls", "refusal", "error")
# A reply may instead be {"variants": [reply, ...]}: run N of a task gets variants[(N-1) % n],
# where the server counts runs per task (FakeLLMServer.run_of). See pick_variant().
REPLY_KEYS = set(REPLY_KINDS) | {"finish_reason", "usage", "delay", "chunk_delay", "model"}
USAGE_KEYS = {"prompt_tokens", "completion_tokens", "reasoning_tokens", "cached_tokens"}
ERROR_KEYS = {"status", "message", "type", "code", "param", "retry_after"}
FINISH_REASONS = {"stop", "length", "content_filter", "tool_calls"}


def load_script(source: str | Path | dict) -> dict:
    """Read and check a script (a path to a fake_llm.json, or the dict itself)."""
    if isinstance(source, dict):
        where, script = "script", source
    else:
        where = str(source)
        try:
            script = json.loads(Path(source).read_text())
        except FileNotFoundError:
            raise ScriptError(f"{where}: no such file") from None
        except json.JSONDecodeError as err:
            raise ScriptError(f"{where}: not valid JSON ({err})") from None
    check_script(script, where)
    return script


def check_script(script: Any, where: str = "script") -> None:
    if not isinstance(script, dict):
        raise ScriptError(f"{where}: the script must be a JSON object")
    _unknown(script, TOP_KEYS, where)
    if "model" in script and not isinstance(script["model"], str):
        raise ScriptError(f"{where}: \"model\" must be a string")
    if "models" in script and not (isinstance(script["models"], list)
                                   and all(isinstance(m, str) for m in script["models"])):
        raise ScriptError(f"{where}: \"models\" must be a list of model names")
    if "embedding_models" in script and not (
            isinstance(script["embedding_models"], list) and script["embedding_models"]
            and all(isinstance(m, str) and m for m in script["embedding_models"])):
        raise ScriptError(f"{where}: \"embedding_models\" must be a non-empty list of model names")
    cache = script.get("prompt_cache")
    if cache is not None:
        if not isinstance(cache, dict):
            raise ScriptError(f"{where}: \"prompt_cache\" must be a JSON object, like "
                              "{\"min_tokens\": 1024, \"block\": 128}")
        _unknown(cache, PROMPT_CACHE_KEYS, f"{where}: prompt_cache")
        for key in sorted(PROMPT_CACHE_KEYS & set(cache)):
            if not (isinstance(cache[key], int) and not isinstance(cache[key], bool)
                    and cache[key] >= 1):
                raise ScriptError(f"{where}: prompt_cache.{key} must be a whole number, 1 or more")
    keys = script.get("api_keys")
    if keys is not None and not (isinstance(keys, list) and keys
                                 and all(isinstance(k, str) and k for k in keys)):
        raise ScriptError(f"{where}: \"api_keys\" must be a non-empty list of keys")
    check_ollama_models(script.get("ollama_models"), where)
    check_llama_cpp(script, where)
    rules = script.get("rules", [])
    if not isinstance(rules, list):
        raise ScriptError(f"{where}: \"rules\" must be a list")
    for i, rule in enumerate(rules):
        here = f"{where}: rules[{i}]" + (f" ({rule.get('name')!r})" if isinstance(rule, dict)
                                         and rule.get("name") else "")
        if not isinstance(rule, dict):
            raise ScriptError(f"{here}: each rule must be a JSON object")
        _unknown(rule, RULE_KEYS, here)
        if ("reply" in rule) == ("replies" in rule):
            raise ScriptError(f"{here}: give exactly one of \"reply\" or \"replies\"")
        when = rule.get("when", {})
        if not isinstance(when, dict):
            raise ScriptError(f"{here}: \"when\" must be a JSON object")
        _unknown(when, WHEN_KEYS, f"{here}.when")
        if "api" in when and when["api"] not in ("openai", "anthropic", "embeddings"):
            raise ScriptError(f"{here}.when: \"api\" is \"openai\", \"anthropic\" or "
                              "\"embeddings\"")
        if when.get("api") == "embeddings":
            check_embedding_rule(rule, when, here)
            continue
        if "last_user_regex" in when:
            try:
                re.compile(when["last_user_regex"])
            except re.error as err:
                raise ScriptError(f"{here}.when: bad last_user_regex ({err})") from None
        if "params" in when and not isinstance(when["params"], dict):
            raise ScriptError(f"{here}.when: \"params\" must be a JSON object")
        replies = [rule["reply"]] if "reply" in rule else rule["replies"]
        if not isinstance(replies, list) or not replies:
            raise ScriptError(f"{here}: \"replies\" must be a non-empty list")
        for j, reply in enumerate(replies):
            check_reply(reply, f"{here}.reply" if "reply" in rule else f"{here}.replies[{j}]")
    if "default" in script:
        check_reply(script["default"], f"{where}: default")


def check_reply(reply: Any, here: str, *, variants_allowed: bool = True) -> None:
    if not isinstance(reply, dict):
        raise ScriptError(f"{here}: a reply must be a JSON object")
    if "variants" in reply:
        if not variants_allowed:
            raise ScriptError(f"{here}: a variant can't hold \"variants\" of its own")
        _unknown(reply, {"variants"}, here)
        variants = reply["variants"]
        if not isinstance(variants, list) or not variants:
            raise ScriptError(f"{here}: \"variants\" must be a non-empty list of replies")
        for k, variant in enumerate(variants):
            check_reply(variant, f"{here}.variants[{k}]", variants_allowed=False)
        return
    _unknown(reply, REPLY_KEYS, here)
    kinds = [k for k in REPLY_KINDS if k in reply]
    if not kinds:
        raise ScriptError(f"{here}: say what to answer: one of {', '.join(REPLY_KINDS)}")
    if len(kinds) > 1 and set(kinds) != {"text", "tool_calls"}:
        raise ScriptError(f"{here}: {' and '.join(kinds)} can't go together (only text and "
                          "tool_calls can)")
    if "text" in reply and not isinstance(reply["text"], str):
        raise ScriptError(f"{here}: \"text\" must be a string")
    if "refusal" in reply and not isinstance(reply["refusal"], str):
        raise ScriptError(f"{here}: \"refusal\" must be a string")
    if "tool_calls" in reply:
        calls = reply["tool_calls"]
        if not isinstance(calls, list) or not calls:
            raise ScriptError(f"{here}: \"tool_calls\" must be a non-empty list")
        for k, call in enumerate(calls):
            if not isinstance(call, dict) or not isinstance(call.get("name"), str):
                raise ScriptError(f"{here}.tool_calls[{k}]: each call needs a \"name\"")
            _unknown(call, {"name", "arguments", "id"}, f"{here}.tool_calls[{k}]")
            if not isinstance(call.get("arguments", {}), (dict, str)):
                raise ScriptError(f"{here}.tool_calls[{k}]: \"arguments\" is an object, or a "
                                  "string (to send arguments that aren't valid JSON)")
    if "error" in reply:
        error = reply["error"]
        if not isinstance(error, dict) or not isinstance(error.get("status"), int):
            raise ScriptError(f"{here}: \"error\" needs a \"status\", like {{\"status\": 429}}")
        _unknown(error, ERROR_KEYS, f"{here}.error")
        if not 400 <= error["status"] <= 599:
            raise ScriptError(f"{here}.error: \"status\" must be 400-599")
    if "finish_reason" in reply and reply["finish_reason"] not in FINISH_REASONS:
        raise ScriptError(f"{here}: \"finish_reason\" is one of {sorted(FINISH_REASONS)}")
    if "usage" in reply:
        if not isinstance(reply["usage"], dict):
            raise ScriptError(f"{here}: \"usage\" must be a JSON object")
        _unknown(reply["usage"], USAGE_KEYS, f"{here}.usage")
    for key in ("delay", "chunk_delay"):
        if key in reply and not (isinstance(reply[key], (int, float)) and 0 <= reply[key] <= MAX_DELAY):
            raise ScriptError(f"{here}: \"{key}\" is a number of seconds, 0 to {MAX_DELAY:g}")


def check_ollama_models(models: Any, where: str) -> None:
    if models is None:
        return
    if not isinstance(models, list):
        raise ScriptError(f"{where}: \"ollama_models\" must be a list of models")
    names = set()
    for i, m in enumerate(models):
        here = f"{where}: ollama_models[{i}]"
        if not isinstance(m, dict):
            raise ScriptError(f"{here}: each model must be a JSON object")
        _unknown(m, OLLAMA_KEYS, here)
        missing = sorted(OLLAMA_REQUIRED - set(m))
        if missing:
            raise ScriptError(f"{here}: missing {', '.join(missing)}")
        for key in ("name", "parameter_size", "quantization_level"):
            if not isinstance(m[key], str) or not m[key]:
                raise ScriptError(f"{here}: \"{key}\" must be a string")
        for key in ("size", "parameter_count", "context_length"):
            if key in m and not (isinstance(m[key], int) and not isinstance(m[key], bool)
                                 and m[key] > 0):
                raise ScriptError(f"{here}: \"{key}\" must be a whole number above 0")
        name = ollama_name(m["name"])
        if name in names:
            raise ScriptError(f"{here}: {name!r} is listed twice")
        names.add(name)


def check_llama_cpp(script: dict, where: str) -> None:
    """"server": "llama.cpp" and the keys that only make sense with it (module 49)."""
    if "server" in script and script["server"] != LLAMA_CPP:
        raise ScriptError(f"{where}: \"server\" can only be \"{LLAMA_CPP}\" (leave it out for a "
                          "plain OpenAI-compatible provider)")
    for key in LLAMA_ONLY_KEYS:
        if key in script and script.get("server") != LLAMA_CPP:
            raise ScriptError(f"{where}: \"{key}\" needs \"server\": \"{LLAMA_CPP}\"")
    for key, low in (("slots", 1), ("ctx_size", 1), ("loading", 0)):
        value = script.get(key, low)
        if not (isinstance(value, int) and not isinstance(value, bool) and value >= low):
            raise ScriptError(f"{where}: \"{key}\" must be a whole number, {low} or more")
    if "model_path" in script and not (isinstance(script["model_path"], str)
                                       and script["model_path"]):
        raise ScriptError(f"{where}: \"model_path\" must be a string")


def check_embedding_rule(rule: dict, when: dict, here: str) -> None:
    """A rule for POST /v1/embeddings: "when" names the model or the embeddings call number,
    and each reply is {"delay": seconds}, {"error": {...}}, or both."""
    extra = sorted(set(when) - EMBEDDING_WHEN_KEYS)
    if extra:
        raise ScriptError(f"{here}.when: an embeddings rule matches only on "
                          f"{', '.join(sorted(EMBEDDING_WHEN_KEYS))}, not {', '.join(extra)}")
    replies = [rule["reply"]] if "reply" in rule else rule["replies"]
    if not isinstance(replies, list) or not replies:
        raise ScriptError(f"{here}: \"replies\" must be a non-empty list")
    for j, reply in enumerate(replies):
        spot = f"{here}.reply" if "reply" in rule else f"{here}.replies[{j}]"
        if not isinstance(reply, dict):
            raise ScriptError(f"{spot}: a reply must be a JSON object")
        if set(reply) - EMBEDDING_REPLY_KEYS:
            raise ScriptError(f"{spot}: an embeddings reply holds only \"error\" and \"delay\" "
                              "(with neither, the vectors come back as usual)")
        check_reply(reply if "error" in reply else {"text": "", **reply}, spot,
                    variants_allowed=False)


def _unknown(obj: dict, allowed: set, here: str) -> None:
    extra = sorted(set(obj) - allowed)
    if extra:
        raise ScriptError(f"{here}: unknown key(s) {', '.join(map(repr, extra))}; "
                          f"allowed: {', '.join(sorted(allowed))}")


# ---------------------------------------------------------------------------------------------
# Reading a request: the text in it, for matching


def _text_of(content: Any) -> str:
    """The text in a message's content: a string, or a list of parts/blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        out = []
        for part in content:
            if isinstance(part, dict):
                if isinstance(part.get("text"), str):
                    out.append(part["text"])
                elif part.get("type") == "tool_result":
                    out.append(_text_of(part.get("content")))
        return "\n".join(out)
    return ""


def _is_tool_result_message(msg: dict) -> bool:
    content = msg.get("content")
    return (msg.get("role") == "user" and isinstance(content, list) and bool(content)
            and all(isinstance(b, dict) and b.get("type") == "tool_result" for b in content))


class Conversation:
    """What the rules look at, the same for both APIs."""

    def __init__(self, api: str, body: dict):
        self.api = api
        self.body = body
        self.messages = [m for m in body.get("messages", []) if isinstance(m, dict)]
        if api == "anthropic":
            self.system = _text_of(body.get("system"))
            self.has_response_format = "output_config" in body
            self.response_format_type = None
        else:
            self.system = "\n".join(_text_of(m.get("content")) for m in self.messages
                                    if m.get("role") in ("system", "developer"))
            rf = body.get("response_format")
            self.has_response_format = isinstance(rf, dict)
            self.response_format_type = rf.get("type") if isinstance(rf, dict) else None
        users = [m for m in self.messages if m.get("role") == "user"
                 and not _is_tool_result_message(m)]
        self.last_user = _text_of(users[-1].get("content")) if users else ""
        # For counting runs: the task is the first message a person wrote, and a request is
        # "fresh" (it starts a run) while nothing has answered yet: no assistant message, and no
        # tool result, anywhere in it.
        self.task = _text_of(users[0].get("content")) if users else ""
        self.fresh = not any(m.get("role") in ("assistant", "tool") or _is_tool_result_message(m)
                             for m in self.messages)
        last = self.messages[-1] if self.messages else {}
        self.last_role = "tool" if _is_tool_result_message(last) else last.get("role")
        self.tool_names = [_tool_name(t) for t in body.get("tools") or [] if isinstance(t, dict)]
        # Content parts (module 44): whether any message carries an image or audio.
        parts = [p for m in self.messages if isinstance(m.get("content"), list)
                 for p in m["content"] if isinstance(p, dict)]
        self.has_image = any(p.get("type") in ("image_url", "image") for p in parts)
        self.has_audio = any(p.get("type") == "input_audio" for p in parts)
        # Set by the server when the script simulates prompt caching: {"prompt", "cached"} tokens.
        self.prompt_cache: dict | None = None

    def all_text(self) -> str:
        return "\n".join([self.system] + [_text_of(m.get("content")) for m in self.messages])


def _tool_name(tool: dict) -> str | None:
    fn = tool.get("function")
    return fn.get("name") if isinstance(fn, dict) else tool.get("name")


def matches(when: dict, conv: Conversation, call: int) -> bool:
    body = conv.body
    for key, want in when.items():
        if key == "api" and conv.api != want:
            return False
        if key == "model" and body.get("model") != want:
            return False
        if key == "last_user" and str(want).lower() not in conv.last_user.lower():
            return False
        if key == "last_user_regex" and not re.search(want, conv.last_user):
            return False
        if key == "system" and str(want).lower() not in conv.system.lower():
            return False
        if key == "has_system" and bool(conv.system) != bool(want):
            return False
        if key == "any_message" and str(want).lower() not in conv.all_text().lower():
            return False
        if key == "has_tools" and bool(conv.tool_names) != bool(want):
            return False
        if key == "tool" and want not in conv.tool_names:
            return False
        if key == "has_response_format" and conv.has_response_format != bool(want):
            return False
        if key == "response_format_type" and conv.response_format_type != want:
            return False
        if key == "stream" and bool(body.get("stream")) != bool(want):
            return False
        if key == "last_role" and conv.last_role != want:
            return False
        if key == "message_count" and len(conv.messages) != want:
            return False
        if key == "min_messages" and len(conv.messages) < want:
            return False
        if key == "call" and call != want:
            return False
        if key == "params" and any(body.get(k, _MISSING) != v for k, v in want.items()):
            return False
        if key == "has_image" and conv.has_image != bool(want):
            return False
        if key == "has_audio" and conv.has_audio != bool(want):
            return False
    return True


_MISSING = object()

# ---------------------------------------------------------------------------------------------
# Building replies


def estimate_tokens(text: str) -> int:
    """A rough token count (about 4 characters a token). Scripts give exact numbers in "usage"."""
    return math.ceil(len(text) / 4) if text else 0


def _arguments_text(call: dict) -> str:
    args = call.get("arguments", {})
    return args if isinstance(args, str) else json.dumps(args)


def _content_of(reply: dict) -> str | None:
    if "json" in reply:
        return json.dumps(reply["json"])
    return reply.get("text")


def _usage_numbers(reply: dict, conv: Conversation) -> dict:
    """prompt, completion (visible + reasoning), reasoning and cached token counts.

    With a simulated prompt cache (conv.prompt_cache), the prompt is counted with the course's
    tokenizer, the same count the cache works on, so cached never exceeds prompt. A number the
    reply's "usage" gives always wins."""
    given = reply.get("usage", {})
    sim = conv.prompt_cache
    visible = (estimate_tokens(_content_of(reply) or "") + estimate_tokens(reply.get("refusal", ""))
               + sum(estimate_tokens(c["name"] + _arguments_text(c)) for c in reply.get("tool_calls", [])))
    reasoning = given.get("reasoning_tokens", 0)
    prompt = given.get("prompt_tokens")
    if prompt is None:
        prompt = sim["prompt"] if sim else estimate_tokens(conv.all_text()) + 3 * len(conv.messages) + 3
    completion = given.get("completion_tokens")
    if completion is None:
        completion = max(visible, 1) + reasoning
    if "cached_tokens" in given:
        cached = given["cached_tokens"]
    else:
        cached = min(sim["cached"], prompt) if sim else 0
    return {"prompt": prompt, "completion": completion, "reasoning": reasoning, "cached": cached}


def openai_usage(n: dict) -> dict:
    return {
        "prompt_tokens": n["prompt"],
        "completion_tokens": n["completion"],
        "total_tokens": n["prompt"] + n["completion"],
        "prompt_tokens_details": {"cached_tokens": n["cached"], "audio_tokens": 0},
        "completion_tokens_details": {"reasoning_tokens": n["reasoning"], "audio_tokens": 0,
                                      "accepted_prediction_tokens": 0,
                                      "rejected_prediction_tokens": 0},
    }


def _finish_reason(reply: dict) -> str:
    if "finish_reason" in reply:
        return reply["finish_reason"]
    return "tool_calls" if "tool_calls" in reply else "stop"


def _tool_calls(reply: dict, ids: Callable[[], str]) -> list[dict]:
    return [{"id": c.get("id") or ids(), "type": "function",
             "function": {"name": c["name"], "arguments": _arguments_text(c)}}
            for c in reply.get("tool_calls", [])]


def openai_completion(reply: dict, conv: Conversation, model: str, cid: str,
                      calls: list[dict]) -> dict:
    message: dict[str, Any] = {"role": "assistant", "content": _content_of(reply),
                               "refusal": reply.get("refusal"), "annotations": []}
    if calls:
        message["tool_calls"] = calls
    return {
        "id": cid, "object": "chat.completion", "created": int(time.time()), "model": model,
        "choices": [{"index": 0, "message": message, "logprobs": None,
                     "finish_reason": _finish_reason(reply)}],
        "usage": openai_usage(_usage_numbers(reply, conv)),
        "service_tier": "default",
    }


def _pieces(text: str) -> list[str]:
    """Split text into word-sized pieces that join back into exactly the same text."""
    pieces = re.findall(r"\s*\S+", text)
    rest = text[len("".join(pieces)):]
    return pieces + ([rest] if rest else [])


def openai_chunks(reply: dict, conv: Conversation, model: str, cid: str,
                  calls: list[dict]) -> list[dict]:
    """The chunks of a streamed reply, in order (without the final [DONE])."""
    created = int(time.time())
    include_usage = bool((conv.body.get("stream_options") or {}).get("include_usage"))

    def chunk(delta: dict, finish: str | None = None, choices: bool = True) -> dict:
        c: dict[str, Any] = {"id": cid, "object": "chat.completion.chunk", "created": created,
                             "model": model, "system_fingerprint": "fp_course_fake",
                             "choices": [{"index": 0, "delta": delta, "logprobs": None,
                                          "finish_reason": finish}] if choices else []}
        if include_usage:
            c["usage"] = None
        return c

    content = _content_of(reply)
    out = [chunk({"role": "assistant", "content": "" if content is not None else None})]
    out += [chunk({"content": p}) for p in _pieces(content or "")]
    out += [chunk({"refusal": p}) for p in _pieces(reply.get("refusal", ""))]
    for index, call in enumerate(calls):
        args = call["function"]["arguments"]
        out.append(chunk({"tool_calls": [{"index": index, "id": call["id"], "type": "function",
                                          "function": {"name": call["function"]["name"],
                                                       "arguments": ""}}]}))
        for start in range(0, len(args), 8):
            out.append(chunk({"tool_calls": [{"index": index,
                                              "function": {"arguments": args[start:start + 8]}}]}))
    out.append(chunk({}, _finish_reason(reply)))
    if include_usage:
        last = chunk({}, choices=False)
        last["usage"] = openai_usage(_usage_numbers(reply, conv))
        out.append(last)
    return out


ANTHROPIC_STOP = {"stop": "end_turn", "length": "max_tokens", "tool_calls": "tool_use",
                  "content_filter": "refusal"}


def anthropic_message(reply: dict, conv: Conversation, model: str, mid: str,
                      ids: Callable[[], str]) -> dict:
    n = _usage_numbers(reply, conv)
    # As Anthropic documents it, input_tokens counts only what was NOT read from the cache:
    # the whole prompt is input_tokens + cache_read_input_tokens (+ cache_creation_input_tokens).
    usage = {"input_tokens": max(n["prompt"] - n["cached"], 0), "output_tokens": n["completion"]}
    if n["cached"]:
        usage["cache_read_input_tokens"] = n["cached"]
    base = {"id": mid, "type": "message", "role": "assistant", "model": model}
    if "refusal" in reply:
        return {**base, "content": [], "stop_reason": "refusal", "stop_sequence": None,
                "stop_details": {"type": "refusal", "category": None,
                                 "explanation": reply["refusal"]}, "usage": usage}
    content: list[dict] = []
    text = _content_of(reply)
    if text is not None:
        content.append({"type": "text", "text": text})
    for call in reply.get("tool_calls", []):
        args = call.get("arguments", {})
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {}
        content.append({"type": "tool_use", "id": call.get("id") or ids(), "name": call["name"],
                        "input": args})
    return {**base, "content": content, "stop_reason": ANTHROPIC_STOP[_finish_reason(reply)],
            "stop_sequence": None, "stop_details": None, "usage": usage}


# ---------------------------------------------------------------------------------------------
# Errors, in each provider's shape

OPENAI_ERROR_TYPES = {400: "invalid_request_error", 401: "invalid_request_error",
                      403: "permission_error", 404: "invalid_request_error",
                      429: "rate_limit_error", 500: "server_error",
                      503: "service_unavailable_error"}
OPENAI_ERROR_CODES = {401: "invalid_api_key", 503: "server_is_overloaded"}
ANTHROPIC_ERROR_TYPES = {400: "invalid_request_error", 401: "authentication_error",
                         403: "permission_error", 404: "not_found_error",
                         413: "request_too_large", 429: "rate_limit_error", 500: "api_error",
                         504: "timeout_error", 529: "overloaded_error"}
DEFAULT_MESSAGES = {
    400: "Bad request.", 401: "Incorrect API key provided.",
    403: "You don't have access to this.", 404: "Not found.",
    429: "Rate limit reached for requests.",
    500: "The server had an error while processing your request.",
    503: "Model temporarily overloaded.",
    529: "Overloaded.",
}


class HTTPError(Exception):
    """An error reply: status, message and optional type/code/param/Retry-After."""

    def __init__(self, status: int, message: str | None = None, *, type: str | None = None,
                 code: str | None = None, param: str | None = None,
                 retry_after: float | None = None):
        super().__init__(message)
        self.status = status
        self.message = message or DEFAULT_MESSAGES.get(status, "Error.")
        self.type, self.code, self.param, self.retry_after = type, code, param, retry_after

    @classmethod
    def from_reply(cls, error: dict) -> "HTTPError":
        return cls(error["status"], error.get("message"), type=error.get("type"),
                   code=error.get("code"), param=error.get("param"),
                   retry_after=error.get("retry_after"))

    def body(self, api: str, request_id: str) -> dict:
        if api == "ollama":  # https://docs.ollama.com/api/errors: {"error": "<message>"}
            return {"error": self.message}
        if api == "anthropic":
            return {"type": "error",
                    "error": {"type": self.type or ANTHROPIC_ERROR_TYPES.get(
                        self.status, "invalid_request_error" if self.status < 500 else "api_error"),
                        "message": self.message},
                    "request_id": request_id}
        return {"error": {"message": self.message,
                          "type": self.type or OPENAI_ERROR_TYPES.get(
                              self.status, "invalid_request_error" if self.status < 500
                              else "server_error"),
                          "param": self.param,
                          "code": self.code if self.code is not None
                          else OPENAI_ERROR_CODES.get(self.status)}}


# ---------------------------------------------------------------------------------------------
# Checking a request like a real provider would


def mask_key(key: str | None) -> str | None:
    """A key with all but its last 4 characters hidden, as providers' dashboards show it."""
    if key is None:
        return None
    return "…" + key[-4:] if len(key) > 8 else "*" * len(key)


def check_openai_body(body: dict) -> None:
    if not isinstance(body.get("model"), str) or not body["model"]:
        raise HTTPError(400, "you must provide a model parameter", param="model")
    messages = body.get("messages")
    if not isinstance(messages, list):
        raise HTTPError(400, "Missing required parameter: 'messages'.", param="messages",
                        code="missing_required_parameter")
    if not messages:
        raise HTTPError(400, "Invalid 'messages': empty array. Expected an array with minimum "
                        "length 1, but got an empty array instead.", param="messages",
                        code="empty_array")
    roles = {"system", "developer", "user", "assistant", "tool"}
    pending: list[str] = []
    for i, msg in enumerate(messages):
        if not isinstance(msg, dict) or msg.get("role") not in roles:
            got = msg.get("role") if isinstance(msg, dict) else msg
            raise HTTPError(400, f"Invalid value: {got!r}. Supported values are: 'system', "
                            "'assistant', 'user', 'tool', and 'developer'.",
                            param=f"messages[{i}].role", code="invalid_value")
        role = msg["role"]
        if role == "tool":
            tid = msg.get("tool_call_id")
            if not isinstance(tid, str):
                raise HTTPError(400, f"Missing required parameter: 'messages[{i}].tool_call_id'.",
                                param=f"messages[{i}].tool_call_id",
                                code="missing_required_parameter")
            if tid not in pending:
                raise HTTPError(400, "Invalid parameter: messages with role 'tool' must be a "
                                "response to a preceding message with 'tool_calls'.",
                                param=f"messages.[{i}].role")
            pending.remove(tid)
            continue
        if pending:
            raise HTTPError(400, "An assistant message with 'tool_calls' must be followed by "
                            "tool messages responding to each 'tool_call_id'. The following "
                            f"tool_call_ids did not have response messages: {', '.join(pending)}",
                            param="messages")
        if role == "assistant" and msg.get("tool_calls"):
            pending = [c.get("id") for c in msg["tool_calls"] if isinstance(c, dict)]
        elif role == "assistant" and "content" not in msg:
            raise HTTPError(400, f"Missing required parameter: 'messages[{i}].content'.",
                            param=f"messages[{i}].content", code="missing_required_parameter")
    if pending:
        raise HTTPError(400, "An assistant message with 'tool_calls' must be followed by tool "
                        "messages responding to each 'tool_call_id'. The following "
                        f"tool_call_ids did not have response messages: {', '.join(pending)}",
                        param="messages")
    for i, tool in enumerate(body.get("tools") or []):
        fn = tool.get("function") if isinstance(tool, dict) else None
        if not (isinstance(tool, dict) and tool.get("type") == "function" and isinstance(fn, dict)
                and isinstance(fn.get("name"), str)):
            raise HTTPError(400, f"Invalid tool at tools[{i}]: each tool is "
                            "{\"type\": \"function\", \"function\": {\"name\": ..., "
                            "\"parameters\": {...}}}.", param=f"tools[{i}]")
    check_response_format(body.get("response_format"))


_DATA_URL = re.compile(r"data:(?P<mime>[^;,]*)(?P<b64>;base64)?,(?P<data>.*)", re.DOTALL)


def _base64_bytes(data: Any, where: str, what: str) -> bytes:
    if not isinstance(data, str) or not data:
        raise HTTPError(400, f"Invalid '{where}': it must be the {what}'s bytes as base64 text, and "
                        "it is empty or not a string.", param=where)
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPError(400, f"Invalid '{where}': it isn't valid base64. Encode the file's bytes "
                        "with base64.b64encode(data).decode(\"ascii\") (b64encode, not "
                        "encodebytes, which adds line breaks), and send that text.",
                        param=where, code="invalid_base64") from None
    if not raw:
        raise HTTPError(400, f"Invalid '{where}': the {what} is empty (0 bytes).", param=where)
    return raw


def _looks_like(raw: bytes, kind: str) -> bool:
    """Whether the bytes start the way a file of this kind does (its 'magic number'). Kinds
    without a reliable signature (HEIC, HEIF, AAC) always pass."""
    signatures = {
        "image/png": raw.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/jpeg": raw.startswith(b"\xff\xd8\xff"),
        "image/webp": raw[:4] == b"RIFF" and raw[8:12] == b"WEBP",
        "wav": raw[:4] == b"RIFF" and raw[8:12] == b"WAVE",
        "mp3": raw.startswith(b"ID3") or (len(raw) > 1 and raw[0] == 0xFF and raw[1] & 0xE0 == 0xE0),
        "flac": raw.startswith(b"fLaC"),
        "ogg": raw.startswith(b"OggS"),
        "aiff": raw[:4] == b"FORM" and raw[8:12] in (b"AIFF", b"AIFC"),
    }
    return signatures.get(kind, True)


def check_content_parts(body: dict) -> tuple[list[dict], list[dict]]:
    """Check every message whose content is a list of parts, as /v1/chat/completions does, and
    return what it carries: ([{"mime", "bytes"}] for each image, [{"format", "bytes"}] for each
    audio clip). A user message may hold text, image_url and input_audio parts; system and
    developer messages only text; assistant messages text and refusal; tool messages text.

    Images must be base64 data URLs of a type Gemini reads (PNG, JPEG, WEBP, HEIC, HEIF): Gemini's
    OpenAI-compatible endpoint documents only those, not web addresses. Audio is
    {"data": <base64>, "format": "wav"} (or mp3, aiff, aac, ogg, flac). The bytes must decode and,
    where the type has a signature, start like that type, so a check can teach each mistake."""
    images: list[dict] = []
    audio: list[dict] = []
    for i, msg in enumerate(body.get("messages") or []):
        content = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(content, list):
            continue
        allowed = PART_TYPES.get(msg.get("role"), ("text",))
        for j, part in enumerate(content):
            here = f"messages[{i}].content[{j}]"
            kind = part.get("type") if isinstance(part, dict) else None
            if not isinstance(kind, str):
                raise HTTPError(400, f"Missing required parameter: '{here}.type'. Each part of a "
                                "message's content is an object with a \"type\": \"text\", "
                                "\"image_url\" or \"input_audio\".", param=f"{here}.type",
                                code="missing_required_parameter")
            if kind not in allowed:
                listed = ", ".join(f"'{t}'" for t in allowed)
                raise HTTPError(400, f"Invalid value: '{kind}'. Supported values for a "
                                f"{msg.get('role')} message's content parts are: {listed}.",
                                param=f"{here}.type", code="invalid_value")
            if kind in ("text", "refusal"):
                if not isinstance(part.get(kind), str):
                    raise HTTPError(400, f"Missing required parameter: '{here}.{kind}': a "
                                    f"\"{kind}\" part needs its text in \"{kind}\".",
                                    param=f"{here}.{kind}", code="missing_required_parameter")
            elif kind == "image_url":
                images.append(_image_part(part, here))
            else:
                audio.append(_audio_part(part, here))
    return images, audio


def _image_part(part: dict, here: str) -> dict:
    image = part.get("image_url")
    url = image.get("url") if isinstance(image, dict) else None
    if not isinstance(url, str):
        raise HTTPError(400, f"Missing required parameter: '{here}.image_url.url'. An image part "
                        "is {\"type\": \"image_url\", \"image_url\": {\"url\": "
                        "\"data:image/png;base64,...\"}}.", param=f"{here}.image_url.url",
                        code="missing_required_parameter")
    if url.startswith(("http://", "https://")):
        raise HTTPError(400, f"Invalid '{here}.image_url.url': send the image itself, as a base64 "
                        "data URL (data:image/png;base64,...), not a web address. Gemini's "
                        "OpenAI-compatible endpoint documents only data URLs.",
                        param=f"{here}.image_url.url", code="invalid_image_url")
    found = _DATA_URL.fullmatch(url)
    if not found or not found["b64"]:
        raise HTTPError(400, f"Invalid '{here}.image_url.url': it isn't a base64 data URL. Write "
                        "data:, the MIME type, ;base64, then the base64 text, e.g. "
                        "f\"data:image/png;base64,{b64}\".", param=f"{here}.image_url.url",
                        code="invalid_image_url")
    mime = found["mime"].lower()
    if mime not in IMAGE_TYPES:
        raise HTTPError(400, f"Invalid '{here}.image_url.url': {mime or 'no MIME type'!s} isn't an "
                        f"image type the model reads. Use one of: {', '.join(IMAGE_TYPES)}.",
                        param=f"{here}.image_url.url", code="invalid_image_format")
    raw = _base64_bytes(found["data"], f"{here}.image_url.url", "image")
    if not _looks_like(raw, mime):
        raise HTTPError(400, f"Unable to process the image in '{here}': its data URL says {mime}, "
                        "but the bytes aren't that kind of image. Read the file in binary mode "
                        "(open(path, \"rb\")) and give the MIME type that matches the file.",
                        param=f"{here}.image_url.url", code="invalid_image")
    return {"mime": mime, "bytes": len(raw)}


def _audio_part(part: dict, here: str) -> dict:
    clip = part.get("input_audio")
    if not isinstance(clip, dict) or "data" not in clip or "format" not in clip:
        raise HTTPError(400, f"Missing required parameter: '{here}.input_audio'. An audio part is "
                        "{\"type\": \"input_audio\", \"input_audio\": {\"data\": <base64 text>, "
                        "\"format\": \"wav\"}}.", param=f"{here}.input_audio",
                        code="missing_required_parameter")
    fmt = clip["format"]
    if fmt not in AUDIO_FORMATS:
        raise HTTPError(400, f"Invalid value: {fmt!r} for '{here}.input_audio.format'. Supported "
                        f"values are: {', '.join(AUDIO_FORMATS)} (the format's name, not a MIME "
                        "type).", param=f"{here}.input_audio.format", code="invalid_value")
    if isinstance(clip["data"], str) and clip["data"].startswith("data:"):
        raise HTTPError(400, f"Invalid '{here}.input_audio.data': send only the base64 text, "
                        "without a data: prefix (the format goes in \"format\").",
                        param=f"{here}.input_audio.data", code="invalid_base64")
    raw = _base64_bytes(clip["data"], f"{here}.input_audio.data", "audio")
    if not _looks_like(raw, fmt):
        raise HTTPError(400, f"Unable to process the audio in '{here}': \"format\" says {fmt}, but "
                        "the bytes aren't that kind of file. Read it in binary mode and name its "
                        "real format.", param=f"{here}.input_audio.data", code="invalid_audio")
    return {"format": fmt, "bytes": len(raw)}


def ollama_name(name: str) -> str:
    """A model name as Ollama files it: a name without a tag means its ':latest' tag."""
    return name if ":" in name else f"{name}:latest"


def ollama_details(m: dict) -> dict:
    family = m.get("family", "llama")
    return {"parent_model": "", "format": m.get("format", "gguf"), "family": family,
            "families": m.get("families", [family]), "parameter_size": m["parameter_size"],
            "quantization_level": m["quantization_level"]}


def ollama_summary(m: dict) -> dict:
    """One model in GET /api/tags."""
    import hashlib

    name = ollama_name(m["name"])
    return {"name": name, "model": name,
            "modified_at": m.get("modified_at", "2026-12-19T10:00:00.000000000Z"),
            "size": m["size"],
            "digest": m.get("digest") or hashlib.sha256(name.encode()).hexdigest(),
            "details": ollama_details(m)}


def ollama_show(m: dict) -> dict:
    """POST /api/show for one model (without "verbose": the big tokenizer arrays are left out, as
    Ollama does)."""
    family = m.get("family", "llama")
    info: dict[str, Any] = {"general.architecture": family}
    if m.get("parameter_count"):
        info["general.parameter_count"] = m["parameter_count"]
    if m["quantization_level"] in GGUF_FILE_TYPES:
        info["general.file_type"] = GGUF_FILE_TYPES[m["quantization_level"]]
    info["general.quantization_version"] = 2
    if m.get("context_length"):
        info[f"{family}.context_length"] = m["context_length"]
    out = {"license": m.get("license", ""), "parameters": m.get("parameters", ""),
           "template": m.get("template", ""), "details": ollama_details(m), "model_info": info,
           "capabilities": m.get("capabilities", ["completion"]),
           "modified_at": m.get("modified_at", "2026-12-19T10:00:00.000000000Z")}
    out["licenses"] = [out["license"]] if out["license"] else []
    return out


def pick_variant(reply: dict | None, run: int | None) -> tuple[dict | None, int | None]:
    """A reply with "variants" answers with one of them: run N of a task gets variants[(N-1) % n]
    (a request with no task, so no run, gets the first). Returns the reply to send and the
    variant's index (None without variants). Running a task 3 times in a row on one server
    gives 3 different runs, the same 3 every time the server starts afresh."""
    if not isinstance(reply, dict) or "variants" not in reply:
        return reply, None
    variants = reply["variants"]
    index = (run - 1) % len(variants) if run else 0
    return variants[index], index


def check_response_format(rf: Any) -> None:
    if rf is None:
        return
    if not isinstance(rf, dict) or rf.get("type") not in ("text", "json_object", "json_schema"):
        raise HTTPError(400, "Invalid 'response_format': its type must be 'text', 'json_object' "
                        "or 'json_schema'.", param="response_format")
    if rf["type"] != "json_schema":
        return
    js = rf.get("json_schema")
    if not isinstance(js, dict):
        raise HTTPError(400, "Missing required parameter: 'response_format.json_schema'.",
                        param="response_format.json_schema", code="missing_required_parameter")
    name = js.get("name")
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name):
        raise HTTPError(400, "Invalid 'response_format.json_schema.name': use 1-64 letters, "
                        "digits, underscores or dashes.", param="response_format.json_schema.name")
    schema = js.get("schema")
    if js.get("strict") is True:
        if not isinstance(schema, dict):
            raise HTTPError(400, "Missing required parameter: 'response_format.json_schema.schema'.",
                            param="response_format.json_schema.schema")
        problem = strict_schema_problem(schema)
        if problem:
            raise HTTPError(400, f"Invalid schema for response_format '{name}': {problem}",
                            param="response_format", code="invalid_json_schema")


def strict_schema_problem(node: Any, context: tuple = ()) -> str | None:
    """The first rule of strict mode a schema breaks, or None: every object must set
    additionalProperties to false and list every property in "required"."""
    if isinstance(node, list):
        for i, item in enumerate(node):
            problem = strict_schema_problem(item, context + (i,))
            if problem:
                return problem
        return None
    if not isinstance(node, dict):
        return None
    if node.get("type") == "object" or "properties" in node:
        if node.get("additionalProperties") is not False:
            return (f"In context={context}, 'additionalProperties' is required to be supplied "
                    "and to be false.")
        props = node.get("properties") or {}
        required = node.get("required")
        missing = [k for k in props if not isinstance(required, list) or k not in required]
        if missing:
            return (f"In context={context}, 'required' is required to be supplied and to be an "
                    f"array including every key in properties. Missing '{missing[0]}'.")
    for key in ("properties", "$defs", "definitions"):
        for name, sub in (node.get(key) or {}).items():
            problem = strict_schema_problem(sub, context + (key, name))
            if problem:
                return problem
    for key in ("items", "anyOf", "allOf"):
        if key in node:
            problem = strict_schema_problem(node[key], context + (key,))
            if problem:
                return problem
    return None


def check_anthropic_body(body: dict) -> None:
    for field in ("model", "max_tokens", "messages"):
        if field not in body:
            raise HTTPError(400, f"{field}: Field required")
    if not isinstance(body["max_tokens"], int) or isinstance(body["max_tokens"], bool):
        raise HTTPError(400, "max_tokens: Input should be a valid integer")
    messages = body["messages"]
    if not isinstance(messages, list) or not messages:
        raise HTTPError(400, "messages: at least one message is required")
    if body.get("stream"):
        raise HTTPError(400, "stream: the course's fake model server doesn't stream on "
                        "/v1/messages. Leave stream out (streaming is practised on "
                        "/v1/chat/completions).")
    for i, msg in enumerate(messages):
        if not isinstance(msg, dict) or msg.get("role") not in ("user", "assistant"):
            raise HTTPError(400, f"messages.{i}.role: Input should be 'user' or 'assistant'. "
                            "(The system prompt goes in the top-level \"system\" field, not in "
                            "messages.)")
        if "content" not in msg:
            raise HTTPError(400, f"messages.{i}.content: Field required")
        uses = [b.get("id") for b in msg["content"] if isinstance(b, dict)
                and b.get("type") == "tool_use"] if isinstance(msg["content"], list) else []
        if not uses:
            continue
        nxt = messages[i + 1] if i + 1 < len(messages) else None
        results = ([b.get("tool_use_id") for b in nxt["content"] if isinstance(b, dict)
                    and b.get("type") == "tool_result"]
                   if isinstance(nxt, dict) and isinstance(nxt.get("content"), list) else [])
        missing = [u for u in uses if u not in results]
        if missing:
            raise HTTPError(400, f"messages.{i + 1}: `tool_use` ids were found without "
                            f"`tool_result` blocks immediately after: {', '.join(missing)}. Each "
                            "`tool_use` block must have a corresponding `tool_result` block in "
                            "the next message.")
    for i, msg in enumerate(messages):
        if not isinstance(msg.get("content"), list):
            continue
        for b in msg["content"]:
            if isinstance(b, dict) and b.get("type") == "tool_result":
                prev = messages[i - 1] if i > 0 else {}
                ids = [x.get("id") for x in prev.get("content", []) if isinstance(x, dict)
                       and x.get("type") == "tool_use"] if isinstance(prev.get("content"), list) else []
                if b.get("tool_use_id") not in ids:
                    raise HTTPError(400, f"messages.{i}.content: unexpected `tool_use_id` found "
                                    f"in `tool_result` blocks: {b.get('tool_use_id')}. Each "
                                    "`tool_result` block must have a corresponding `tool_use` "
                                    "block in the previous message.")


# ---------------------------------------------------------------------------------------------
# The server


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30
    server: "FakeLLMServer"

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_DELETE(self):
        self._handle("DELETE")

    # -- one request

    def _handle(self, method: str) -> None:
        path = self.path.split("?", 1)[0]
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length > 0 else b""
        api = ("anthropic" if path.rstrip("/") == "/v1/messages" else
               "ollama" if path.startswith("/api/") else "openai")
        record = self.server.record(method, path, self.headers, raw, api)
        self.record, self.api = record, api
        try:
            if api == "ollama":
                self._ollama(method, path, record)
            elif path in ("/v1/chat/completions", "/v1/messages"):
                if method != "POST":
                    raise HTTPError(405, f"{path} takes POST requests, not {method}.")
                self._model_request(path, record)
            elif path == "/v1/embeddings":
                if method != "POST":
                    raise HTTPError(405, f"{path} takes POST requests, not {method}.")
                self._embeddings(record)
            elif path == "/v1/models" or path.startswith("/v1/models/"):
                if method != "GET":
                    raise HTTPError(405, f"{path} takes GET requests, not {method}.")
                self._authenticate(record)
                self._models(path)
            elif self.server.llama_cpp and path in ("/health", "/v1/health", "/props"):
                if method != "GET":
                    raise HTTPError(405, f"{path} takes GET requests, not {method}.")
                self._llama_cpp(path, record)
            else:
                raise HTTPError(404, unknown_url_message(method, path), code="unknown_url")
        except HTTPError as err:
            self._send_error(err)

    def _authenticate(self, record: dict) -> None:
        if self.api == "anthropic":
            key = self.headers.get("x-api-key")
            record["key"] = mask_key(key)
            if not key:
                hint = (" You sent an Authorization header: this API wants the key in an "
                        "x-api-key header instead." if self.headers.get("Authorization") else "")
                raise HTTPError(401, "x-api-key header is required." + hint)
            if not self.server.key_ok(key):
                raise HTTPError(401, "invalid x-api-key")
        else:
            auth = self.headers.get("Authorization")
            key = auth[7:].strip() if auth and auth.startswith("Bearer ") else None
            record["key"] = mask_key(key)
            if auth is None and self.server.llama_cpp and self.server.api_keys is None:
                # llama-server started without --api-key takes requests with no key at all.
                record["auth_ok"] = True
                return
            if auth is None:
                raise HTTPError(401, "You didn't provide an API key. You need to provide your API "
                                "key in an Authorization header using Bearer auth (i.e. "
                                "Authorization: Bearer YOUR_KEY).")
            if not key:
                raise HTTPError(401, "Your Authorization header isn't 'Bearer YOUR_KEY'. Write the "
                                "word Bearer, one space, then your key (and check the key isn't "
                                "empty).")
            if not self.server.key_ok(key):
                raise HTTPError(401, f"Incorrect API key provided: {mask_key(key)}.")
        record["auth_ok"] = True

    def _model_request(self, path: str, record: dict) -> None:
        self._authenticate(record)
        if self.api == "anthropic" and not self.headers.get("anthropic-version"):
            raise HTTPError(400, "anthropic-version: header is required (for example "
                            "anthropic-version: 2026-10-21).")
        body = record["body"]
        if not isinstance(body, dict):
            raise HTTPError(400, "We could not parse the JSON body of your request. The body "
                            "must be one JSON object: send it with json=... (not data=...), "
                            "and the Content-Type header application/json.")
        record["stream"] = bool(body.get("stream"))
        (check_anthropic_body if self.api == "anthropic" else check_openai_body)(body)
        if self.api == "openai":
            record["images"], record["audio"] = check_content_parts(body)
        models = self.server.script.get("models")
        if models and body["model"] not in models:
            raise HTTPError(404, f"The model `{body['model']}` does not exist or you do not have "
                            f"access to it. Models here: {', '.join(models)}.",
                            code="model_not_found")
        conv = Conversation(self.api, body)
        record["run"] = self.server.run_of(conv)
        reply, name = self.server.choose(conv)
        record["rule"] = name
        reply, record["variant"] = pick_variant(reply, record["run"])
        if reply is None:
            raise HTTPError(400, no_rule_message(conv), code="no_matching_rule")
        if "error" not in reply:
            conv.prompt_cache = self.server.prompt_cache(conv)
        if "error" in reply or not self.server.llama_cpp:
            if reply.get("delay"):
                if self.server.stopping.wait(reply["delay"]):
                    return
            if "error" in reply:
                raise HTTPError.from_reply(reply["error"])
        model = reply.get("model") or body["model"]
        if self.api == "anthropic":
            msg = anthropic_message(reply, conv, model, self.server.new_id("msg_fake_"),
                                    lambda: self.server.new_id("toolu_fake_"))
            return self._send_json(200, msg)
        cid = self.server.new_id("chatcmpl-fake")
        calls = _tool_calls(reply, lambda: self.server.new_id("call_fake_"))
        if self.server.llama_cpp:
            return self._llama_cpp_reply(reply, conv, model, cid, calls)
        if body.get("stream"):
            return self._send_stream(openai_chunks(reply, conv, model, cid, calls),
                                     reply.get("chunk_delay", 0))
        self._send_json(200, openai_completion(reply, conv, model, cid, calls))

    def _llama_cpp_reply(self, reply: dict, conv: Conversation, model: str, cid: str,
                         calls: list[dict]) -> None:
        """A reply as llama-server sends it (module 49): the same JSON or chunks, plus its
        `timings`. The reply's `delay` is the prompt processing (prefill) and `chunk_delay` the
        time to generate each word-sized piece, streamed or not, and the timings report what
        was really waited. With "slots", only that many requests generate at once: the rest
        queue for a free slot, as on a server started with --parallel N."""
        slots = self.server.slots
        while not slots.acquire(timeout=0.1):  # the time spent queueing isn't in the timings
            if self.server.stopping.is_set():
                return
        try:
            started = time.perf_counter()
            if reply.get("delay") and self.server.stopping.wait(reply["delay"]):
                return
            prompt_s = time.perf_counter() - started
            numbers = _usage_numbers(reply, conv)
            per_piece = reply.get("chunk_delay", 0)
            if conv.body.get("stream"):
                generating = time.perf_counter()
                return self._send_stream(
                    openai_chunks(reply, conv, model, cid, calls), per_piece,
                    last=lambda: {"timings": llama_timings(
                        numbers, prompt_s, time.perf_counter() - generating)})
            generating = time.perf_counter()
            pieces = len(_pieces(_content_of(reply) or reply.get("refusal", ""))) or 1
            if per_piece and self.server.stopping.wait(per_piece * pieces):
                return
            completion = openai_completion(reply, conv, model, cid, calls)
            completion["timings"] = llama_timings(numbers, prompt_s,
                                                  time.perf_counter() - generating)
            self._send_json(200, completion)
        finally:
            slots.release()

    def _llama_cpp(self, path: str, record: dict) -> None:
        """llama-server's GET /health (and /v1/health) and GET /props, with no key, as there.
        Shapes from tools/server/README.md and server-context.cpp at llama.cpp v1.2.0."""
        record["auth_ok"] = True
        script = self.server.script
        if path != "/props":
            with self.server.lock:
                self.server.health_checks += 1
                loading = self.server.health_checks <= script.get("loading", 0)
            if loading:
                return self._send_json(503, {"error": {"code": 503, "message": "Loading model",
                                                       "type": "unavailable_error"}})
            return self._send_json(200, {"status": "ok"})
        model = script.get("model", DEFAULT_MODEL)
        slots = script.get("slots", 1)
        self._send_json(200, {
            "default_generation_settings": {"n_ctx": script.get("ctx_size", 4096) // slots,
                                            "params": {"temperature": 0.8, "top_k": 40,
                                                       "top_p": 0.95, "n_predict": -1}},
            "total_slots": slots,
            "model_alias": model,
            "model_path": script.get("model_path", f"/models/{model}.gguf"),
            "modalities": {"vision": False, "video": False, "audio": False},
            "build_info": "b0-course-fake",
            "is_sleeping": False,
        })

    def _embeddings(self, record: dict) -> None:
        """POST /v1/embeddings, in OpenAI's shape: real vectors from the course's embedding model."""
        self._authenticate(record)
        body = record["body"]
        if not isinstance(body, dict):
            raise HTTPError(400, "We could not parse the JSON body of your request. The body "
                            "must be one JSON object: send it with json=... (not data=...).")
        model = body.get("model")
        if not isinstance(model, str) or not model:
            raise HTTPError(400, "you must provide a model parameter", param="model")
        allowed = self.server.script.get("embedding_models")
        if allowed and model not in allowed:
            raise HTTPError(404, f"The model `{model}` does not exist or you do not have access to "
                            f"it. Embedding models here: {', '.join(allowed)}.",
                            code="model_not_found")
        texts = embedding_inputs(body)
        fmt = body.get("encoding_format", "float")
        if fmt == "base64":
            raise HTTPError(400, "The course's fake model sends embeddings only as lists of "
                            "numbers: leave encoding_format out, or set it to \"float\". (Real "
                            "APIs can also pack them into base64 text, which is smaller but has "
                            "to be decoded.)", param="encoding_format")
        if fmt != "float":
            raise HTTPError(400, f"Invalid value for 'encoding_format': {fmt!r}. Supported values "
                            "are: 'float' and 'base64'.", param="encoding_format",
                            code="invalid_value")
        dims = body.get("dimensions")
        if dims is not None and (not isinstance(dims, int) or isinstance(dims, bool) or dims < 1):
            raise HTTPError(400, f"Invalid 'dimensions': {dims!r}. It must be a whole number, 1 or "
                            "more.", param="dimensions")
        reply, record["rule"] = self.server.choose_embedding(model)
        if reply.get("delay") and self.server.stopping.wait(reply["delay"]):
            return
        if "error" in reply:
            raise HTTPError.from_reply(reply["error"])
        vectors = self.server.embed(texts)
        if dims is not None and dims < vectors.shape[1]:
            vectors = shorten(vectors, dims)
        from course.tokenizer import count_tokens

        tokens = sum(count_tokens(t) for t in texts)
        self._send_json(200, {
            "object": "list",
            "data": [{"object": "embedding", "index": i, "embedding": row.tolist()}
                     for i, row in enumerate(vectors)],
            "model": model,
            "usage": {"prompt_tokens": tokens, "total_tokens": tokens},
        })

    def _ollama(self, method: str, path: str, record: dict) -> None:
        """Ollama's own API (module 40): GET /api/tags lists the script's ollama_models, POST
        /api/show describes one. No key, as on a local Ollama; errors are {"error": "..."}."""
        models = self.server.script.get("ollama_models")
        endpoint = path.rstrip("/")
        if endpoint not in ("/api/tags", "/api/show"):
            raise HTTPError(404, f"404 page not found: {method} {path}. The course's fake model "
                            "answers only /api/tags and /api/show of Ollama's own API; chat goes "
                            "to the OpenAI-compatible /v1/chat/completions.")
        if models is None:
            raise HTTPError(404, f"This module's fake model doesn't serve Ollama's own API ({path}): "
                            "only the OpenAI-compatible endpoints under /v1.")
        want = "GET" if endpoint == "/api/tags" else "POST"
        if method != want:
            raise HTTPError(405, f"{endpoint} takes {want} requests, not {method}.")
        record["auth_ok"] = True
        if endpoint == "/api/tags":
            return self._send_json(200, {"models": [ollama_summary(m) for m in models]})
        body = record["body"]
        if not isinstance(body, dict):
            raise HTTPError(400, "invalid request body: send one JSON object, like "
                            "{\"model\": \"smollm2:360m\"}, with json=...")
        name = body.get("model") or body.get("name")
        if not isinstance(name, str) or not name:
            raise HTTPError(400, "model is required")
        found = next((m for m in models if ollama_name(m["name"]) == ollama_name(name)), None)
        if found is None:
            raise HTTPError(404, f"model '{name}' not found")
        self._send_json(200, ollama_show(found))

    def _models(self, path: str) -> None:
        names = self.server.model_names()
        objects = [{"id": n, "object": "model", "created": 1765411200, "owned_by": "course"}
                   for n in names]
        if path.rstrip("/") == "/v1/models":
            return self._send_json(200, {"object": "list", "data": objects})
        wanted = path[len("/v1/models/"):]
        for obj in objects:
            if obj["id"] == wanted:
                return self._send_json(200, obj)
        raise HTTPError(404, f"The model `{wanted}` does not exist or you do not have access to it.",
                        code="model_not_found")

    # -- sending

    def _send_error(self, err: HTTPError) -> None:
        headers = {}
        if err.retry_after is not None:
            headers["Retry-After"] = f"{err.retry_after:g}"
        self._send_json(err.status, err.body(self.api, self.server.new_id("req_fake_")), headers)

    def _send_json(self, status: int, data: dict, headers: dict | None = None) -> None:
        body = json.dumps(data).encode()
        self.record["status"] = status
        self.server.log_line(self.record)
        try:
            self.send_response_only(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header(FAKE_HEADER, self.server.slug or "1")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            self.close_connection = True

    def _send_stream(self, chunks: list[dict], delay: float,
                     last: Callable[[], dict] | None = None) -> None:
        """Send the chunks as server-sent events, `delay` seconds apart. `last`, if given, adds
        its fields to the last chunk just before it goes (llama.cpp's timings)."""
        self.record["status"] = 200
        self.server.log_line(self.record)
        try:
            self.send_response_only(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Transfer-Encoding", "chunked")
            self.send_header(FAKE_HEADER, self.server.slug or "1")
            self.end_headers()
            for i, chunk in enumerate([*chunks, None]):
                if chunk is not None and last is not None and i == len(chunks) - 1:
                    chunk = {**chunk, **last()}
                event = "data: [DONE]\n\n" if chunk is None else f"data: {json.dumps(chunk)}\n\n"
                data = event.encode()
                self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
                self.wfile.flush()
                if delay and self.server.stopping.wait(delay):
                    break
            self.wfile.write(b"0\r\n\r\n")
        except OSError:
            self.close_connection = True

    def log_message(self, format, *args):
        pass


def unknown_url_message(method: str, path: str) -> str:
    message = f"Unknown request URL: {method} {path}. Please check the URL for typos."
    if path.rstrip("/") in ("/chat/completions", "/models", "/messages", "/embeddings"):
        message += (f" Did you mean /v1{path}? An OpenAI-compatible base URL ends in /v1, "
                    "like http://127.0.0.1:8100/v1.")
    elif path.startswith("/v1/v1/"):
        rest = path[len("/v1/v1"):]
        message += (" The path has /v1 twice: your base URL already ends in /v1, so add only "
                    f"{rest} to it.")
    return message


def embedding_inputs(body: dict) -> list[str]:
    """The texts to embed: `input` is one string or a list of strings, checked as OpenAI does."""
    if "input" not in body:
        raise HTTPError(400, "Missing required parameter: 'input'.", param="input",
                        code="missing_required_parameter")
    given = body["input"]
    texts = [given] if isinstance(given, str) else given
    if (isinstance(texts, list) and texts
            and all(isinstance(t, (int, list)) and not isinstance(t, bool) for t in texts)):
        raise HTTPError(400, "The course's fake model takes text only: send 'input' as a string "
                        "or a list of strings, not token ids.", param="input")
    if not isinstance(texts, list) or not all(isinstance(t, str) for t in texts):
        raise HTTPError(400, "Invalid 'input': it must be a string or a list of strings.",
                        param="input")
    if not texts:
        raise HTTPError(400, "Invalid 'input': empty array. Expected an array with minimum "
                        "length 1, but got an empty array instead.", param="input",
                        code="empty_array")
    empty = [i for i, t in enumerate(texts) if not t.strip()]
    if empty:
        where = "'input'" if isinstance(given, str) else f"'input[{empty[0]}]'"
        raise HTTPError(400, f"Invalid {where}: it is empty. Every text to embed needs at least "
                        "one character that isn't a space.", param="input")
    if len(texts) > MAX_EMBEDDING_INPUTS:
        raise HTTPError(400, f"Invalid 'input': {len(texts)} texts in one request, and the "
                        f"limit is {MAX_EMBEDDING_INPUTS}. Send them in batches.", param="input")
    return texts


def shorten(vectors, dims: int):
    """Keep the first `dims` numbers of each vector and scale it back to length 1, as OpenAI's
    text-embedding-3 models do with `dimensions` (Gemini's gemini-embedding-001 leaves the
    scaling to you)."""
    import numpy as np

    cut = vectors[:, :dims]
    norms = np.linalg.norm(cut, axis=1, keepdims=True)
    return cut / np.where(norms == 0, 1, norms)


def prompt_text(conv: Conversation) -> str:
    """The request as one text, in the order providers build a prompt (and cache it): the tool
    definitions, then the system prompt (Anthropic's top-level one), then each message's role,
    its content and its tool calls."""
    parts = [f"<tool>{json.dumps(t, sort_keys=True)}" for t in conv.body.get("tools") or []]
    if conv.api == "anthropic" and conv.system:
        parts.append(f"<system>{conv.system}")
    for msg in conv.messages:
        content = msg.get("content")
        others = ([json.dumps(b, sort_keys=True) for b in content
                   if isinstance(b, dict) and not isinstance(b.get("text"), str)]
                  if isinstance(content, list) else [])
        calls = [json.dumps(c, sort_keys=True) for c in msg.get("tool_calls") or []]
        parts.append(f"<{msg.get('role')}>" + _text_of(content) + "".join(others + calls))
    return "\n".join(parts)


def common_prefix(a: list[int], b: list[int]) -> int:
    """How many items `a` and `b` share at the start."""
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    return i


def llama_timings(n: dict, prompt_s: float, predicted_s: float) -> dict:
    """llama-server's `timings` object (server_slot_stats::to_json at llama.cpp v1.2.0), from the
    reply's token counts and the seconds the fake really waited for each phase. predicted_n is
    usage.completion_tokens; prompt_n the prompt tokens not served from the cache (cache_n)."""
    prompt_n, predicted_n = n["prompt"] - n["cached"], n["completion"]
    prompt_ms, predicted_ms = max(prompt_s * 1000, 0.001), max(predicted_s * 1000, 0.001)
    return {
        "cache_n": n["cached"],
        "prompt_n": prompt_n,
        "prompt_ms": round(prompt_ms, 3),
        "prompt_per_token_ms": prompt_ms / max(prompt_n, 1),
        "prompt_per_second": 1000 * prompt_n / prompt_ms,
        "predicted_n": predicted_n,
        "predicted_ms": round(predicted_ms, 3),
        "predicted_per_token_ms": predicted_ms / max(predicted_n, 1),
        "predicted_per_second": 1000 * predicted_n / predicted_ms,
    }


def no_rule_message(conv: Conversation) -> str:
    asked = conv.last_user if len(conv.last_user) <= 80 else conv.last_user[:77] + "..."
    return ("The course's fake model has no reply for this request. It matches requests by what "
            f"they contain; this one's last user message was {asked!r}, with "
            f"{len(conv.messages)} message(s)" + (f" and tools {conv.tool_names}"
                                                  if conv.tool_names else "")
            + ". Check you are sending what the task asks for.")


class FakeLLMServer(ThreadingHTTPServer):
    """The fake model server, answering from `script`. Port 0 picks a free port.

    `requests` lists every request it got, oldest first, each a dict:
        method, path, headers (lower-case names, keys masked), body (parsed JSON or None),
        raw_body (text, when the body wasn't JSON), api ("openai" | "anthropic" | "ollama"),
        key (the key sent, masked to its last 4 characters), auth_ok, stream, rule (the name or
        index of the rule that answered), run (which run of its task), variant, images and audio
        (what a chat request's content parts carried: [{"mime", "bytes"}], [{"format",
        "bytes"}]), status.
    """

    request_queue_size = 64  # the default, 5, resets a burst of new connections (a benchmark's)

    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, script: dict, port: int = 0, api_keys: list[str] | None = None,
                 log: Callable[[str], None] | None = None):
        super().__init__(("127.0.0.1", port), Handler)
        self.script = script
        self.slug: str | None = None  # the module it serves, sent in FAKE_HEADER when known
        self.api_keys = api_keys if api_keys is not None else script.get("api_keys")
        self.log = log
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.requests: list[dict] = []
        self.calls = 0
        self.embedding_calls = 0  # counted apart, so embeddings never shift a chat rule's "call"
        self.health_checks = 0  # llama.cpp mode: GET /health answers 503 for the first "loading"
        self.llama_cpp = script.get("server") == LLAMA_CPP
        # llama.cpp mode: how many requests may generate at once (--parallel); 1 by default
        self.slots = threading.BoundedSemaphore(script.get("slots", 1))
        self.hits: dict[int, int] = {}
        self._ids = itertools.count(1)
        # "<api>:<model>" -> earlier prompts to that model, as token ids (for prompt_cache)
        self.prompts: dict[str, list[list[int]]] = {}
        # Runs of each task (see run_of): how often each way of starting one was seen, and the
        # latest run of each task.
        self.starts: dict[tuple, int] = {}
        self.latest_run: dict[tuple, int] = {}
        self.model_error: AssertionError | None = None  # why the embedding model wouldn't load

    @property
    def url(self) -> str:
        """The server's root, e.g. http://127.0.0.1:8100 (Anthropic-style clients add /v1/messages)."""
        return f"http://127.0.0.1:{self.server_address[1]}"

    @property
    def base_url(self) -> str:
        """The OpenAI-compatible base URL, ending in /v1: add /chat/completions to it."""
        return self.url + "/v1"

    @property
    def model_requests(self) -> list[dict]:
        """Only the requests sent to a model (/v1/chat/completions or /v1/messages)."""
        return [r for r in self.requests if r["path"] in ("/v1/chat/completions", "/v1/messages")]

    @property
    def embedding_requests(self) -> list[dict]:
        """Only the requests sent to /v1/embeddings."""
        return [r for r in self.requests if r["path"] == "/v1/embeddings"]

    @property
    def ollama_requests(self) -> list[dict]:
        """Only the requests sent to Ollama's own API (/api/tags, /api/show)."""
        return [r for r in self.requests if r["api"] == "ollama"]

    @property
    def last_request(self) -> dict | None:
        return self.requests[-1] if self.requests else None

    def clear(self) -> None:
        """Forget the requests so far, and start call counts, reply sequences and run counts again."""
        with self.lock:
            self.requests.clear()
            self.calls = 0
            self.embedding_calls = 0
            self.health_checks = 0
            self.hits.clear()
            self.prompts.clear()
            self.starts.clear()
            self.latest_run.clear()

    def model_names(self) -> list[str]:
        chat = list(self.script.get("models") or [self.script.get("model", DEFAULT_MODEL)])
        return chat + [m for m in self.script.get("embedding_models") or [] if m not in chat]

    # -- prompt caching (simulated) and embeddings

    def prompt_cache(self, conv: Conversation) -> dict | None:
        """{"prompt": tokens, "cached": tokens} when the script sets "prompt_cache", else None.

        The longest run of tokens this request starts with that an earlier request to the same
        model on this server also started with counts as cached, once it reaches min_tokens,
        rounded down to a multiple of block. On /v1/messages only when the request asks for
        caching with cache_control (at the top level or on a block), as Anthropic requires."""
        settings = self.script.get("prompt_cache")
        if settings is None:
            return None
        from course.tokenizer import load_tokenizer

        ids = load_tokenizer().encode(prompt_text(conv), add_special_tokens=False).ids
        wants = conv.api != "anthropic" or "cache_control" in json.dumps(conv.body)
        model = f"{conv.api}:{conv.body.get('model', '')}"
        prefix = 0
        if wants:
            with self.lock:
                earlier = self.prompts.setdefault(model, [])
                prefix = max((common_prefix(ids, old) for old in earlier), default=0)
                earlier.append(ids)
                del earlier[:-64]
        block = settings.get("block", 128)
        cached = prefix // block * block if prefix >= settings.get("min_tokens", 1024) else 0
        return {"prompt": len(ids), "cached": cached}

    def preload(self) -> None:
        """Load the embedding model now if the script has embedding models, so the first request
        doesn't wait seconds for it. A failure is kept in model_error, not raised."""
        if self.script.get("embedding_models"):
            from course import embeddings

            try:
                embeddings.load_model()
            except AssertionError as err:  # a FriendlyFailure: no model, and no way to fetch it
                self.model_error = err

    def embed(self, texts: list[str]):
        from course import embeddings

        try:
            return embeddings.embed(texts)
        except AssertionError as err:  # a FriendlyFailure
            self.model_error = err
            raise HTTPError(500, "The course's fake model server couldn't load its embedding "
                            f"model. {getattr(err, 'friendly', err)}") from None

    def key_ok(self, key: str) -> bool:
        return bool(key) and (self.api_keys is None or key in self.api_keys)

    def new_id(self, prefix: str) -> str:
        return f"{prefix}{next(self._ids):06d}"

    def record(self, method: str, path: str, headers, raw: bytes, api: str) -> dict:
        shown = {}
        for name, value in headers.items():
            low = name.lower()
            if low == "authorization":
                scheme, _, key = value.partition(" ")
                value = f"{scheme} {mask_key(key)}" if key else mask_key(value)
            elif low == "x-api-key":
                value = mask_key(value)
            shown[low] = value
        text = raw.decode("utf-8", "replace")
        try:
            body = json.loads(text) if text else None
        except json.JSONDecodeError:
            body = None
        rec = {"method": method, "path": path, "headers": shown, "body": body,
               "raw_body": text if body is None and text else None, "api": api, "key": None,
               "auth_ok": False, "stream": False, "rule": None, "run": None, "variant": None,
               "images": [], "audio": [], "status": None}
        with self.lock:
            self.requests.append(rec)
        return rec

    def run_of(self, conv: Conversation) -> int | None:
        """Which run of its task this request belongs to (1, 2, 3, ...), or None when it has no
        task (no message a person wrote).

        The task is the first user message. A fresh request (no assistant message or tool result
        yet) starts a run: run N is the Nth time this server has seen that same start, meaning
        the same API, model, system prompt, tool names and task. So a plan call and the tool
        loop's first call of one run, which differ in system prompt or tools (they must, for the
        script to answer them differently), each count 1 on the first run and 2 on the second.
        Every other request belongs to the latest run of its task. Counts live in memory: they
        start again when the server does (or on clear()), and two runs of one task at the same
        time can't be told apart."""
        if not conv.task:
            return None
        task = (conv.api, conv.task)
        with self.lock:
            if conv.fresh:
                start = (conv.api, conv.body.get("model"), conv.system, tuple(conv.tool_names),
                         conv.task)
                self.starts[start] = self.starts.get(start, 0) + 1
                self.latest_run[task] = self.starts[start]
            return self.latest_run.get(task, 1)

    def choose(self, conv: Conversation) -> tuple[dict | None, str | int | None]:
        """The reply for this request: the first rule that matches, else the default."""
        with self.lock:
            self.calls += 1
            call = self.calls
            for i, rule in enumerate(self.script.get("rules", [])):
                if matches(rule.get("when", {}), conv, call):
                    self.hits[i] = self.hits.get(i, 0) + 1
                    replies = [rule["reply"]] if "reply" in rule else rule["replies"]
                    return replies[min(self.hits[i], len(replies)) - 1], rule.get("name", i)
        if "default" in self.script:
            return self.script["default"], "default"
        return None, None

    def choose_embedding(self, model: str) -> tuple[dict, str | int | None]:
        """The first embeddings rule ("api": "embeddings") that matches this request, as
        (reply, rule name); ({}, None) when none does, and the vectors come back as usual.
        `call` counts embeddings requests only."""
        with self.lock:
            self.embedding_calls += 1
            for i, rule in enumerate(self.script.get("rules", [])):
                when = rule.get("when", {})
                if (when.get("api") != "embeddings" or when.get("model", model) != model
                        or when.get("call", self.embedding_calls) != self.embedding_calls):
                    continue
                self.hits[i] = self.hits.get(i, 0) + 1
                replies = [rule["reply"]] if "reply" in rule else rule["replies"]
                return replies[min(self.hits[i], len(replies)) - 1], rule.get("name", i)
        return {}, None

    def log_line(self, rec: dict) -> None:
        if self.log:
            variant = (f", run {rec['run']}, variant {rec['variant']}"
                       if rec.get("variant") is not None else "")
            rule = f"  (rule {rec['rule']!r}{variant})" if rec.get("rule") is not None else ""
            self.log(f"{rec['method']} {rec['path']} -> {rec['status']}{rule}")

    def handle_error(self, request, client_address):
        pass  # a client hung up early: nothing to report

    def stop(self) -> None:
        self.stopping.set()
        self.shutdown()
        self.server_close()


def start_in_thread(script: dict, port: int = 0, api_keys: list[str] | None = None) -> FakeLLMServer:
    server = FakeLLMServer(script, port=port, api_keys=api_keys)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05},
                              daemon=True)
    thread.start()
    server.thread = thread
    return server


def _running_slug(port: int) -> str | None:
    """Which module the fake model already on `port` serves, or None if it can't tell."""
    import http.client

    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        conn.request("GET", "/v1/models")
        value = conn.getresponse().getheader(FAKE_HEADER)
        conn.close()
    except (OSError, http.client.HTTPException):
        return None
    return value if value and value != "1" else None


def _port_in_use(port: int, slug: str) -> str:
    other = f"uv run course fake-llm {slug} --port {port + 1}"
    running = _running_slug(port)
    if running == slug:
        return (f"Port {port} is already in use: the fake model for {slug} is already running in "
                "another terminal. Use that one.")
    if running:
        return (f"Port {port} is already in use by the fake model for {running}, a different "
                f"module, so its replies won't fit {slug}. Stop it with Ctrl+C in its terminal and "
                f"run this again. Or run this one on another port ({other}) and change the port "
                f"in work/{slug}/.env to match.")
    return (f"Port {port} is already in use. If the fake model server is running in another "
            "terminal, check that its first line names " + slug + ": if it does, use that one; "
            "if not, stop it with Ctrl+C there and run this again. Or pick another port "
            f"({other}) and change the port in work/{slug}/.env to match.")


def serve(script_path: Path, slug: str, port: int = PORT) -> int:
    """Run the server in the foreground for a learner (`uv run course fake-llm <slug>`)."""
    try:
        script = load_script(script_path)
    except ScriptError as err:
        print(f"The fake model's script is broken: {err}", file=sys.stderr)
        return 1
    try:
        server = FakeLLMServer(script, port=port, log=lambda line: print(line, flush=True))
    except OSError:
        print(_port_in_use(port, slug), file=sys.stderr)
        return 1
    server.slug = slug
    keys = script.get("api_keys")
    key_line = (f"It accepts only the key {keys[0]}" if keys and len(keys) == 1 else
                f"It accepts only these keys: {', '.join(keys)}" if keys else
                f"Any key that isn't empty works, for example {TEST_KEY}")
    print(f"Fake model server for {slug}, with {', '.join(server.model_names())}", flush=True)
    if script.get("embedding_models"):  # before Ready:, so the first request never waits for it
        print("  Loading the embedding model...", flush=True)
        server.preload()
        if server.model_error:
            print(f"Warning: {getattr(server.model_error, 'friendly', server.model_error)}",
                  file=sys.stderr, flush=True)
    print(f"  OpenAI-compatible base URL: {server.base_url}", flush=True)
    print(f"  Anthropic-style messages:   {server.url}/v1/messages", flush=True)
    if script.get("embedding_models"):
        print(f"  Embeddings:                 {server.base_url}/embeddings, with "
              f"{', '.join(script['embedding_models'])}", flush=True)
    if script.get("ollama_models") is not None:
        print(f"  Ollama's own API:           {server.url}/api/tags and {server.url}/api/show "
              "(no key)", flush=True)
    if server.llama_cpp:
        print(f"  Like llama.cpp's server:    {server.url}/health and {server.url}/props, "
              f"{script.get('slots', 1)} slot(s)", flush=True)
    print(f"  {key_line}. It never calls a real model.", flush=True)
    print(f"{READY} {server.base_url}  (press Ctrl+C to stop it)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.", flush=True)
    finally:
        server.stopping.set()
        server.server_close()
    return 0


# ---------------------------------------------------------------------------------------------
# In the background, for CI: `uv run course fake-llm <slug> --background`, then `--stop`


def _state_file(state: Path, port: int) -> Path:
    return state / f"port-{port}.json"


def start_background(command: list[str], slug: str, port: int, state: Path, *, cwd: Path,
                     timeout: float = 90) -> int:
    """Start `command` (a `course fake-llm <slug> --port <port>`) as a detached process and return
    once it answers, printing the same `Ready: <base_url>` line last. Its output goes to a log in
    `state` (.cache/course-fake-llm/ in the course folder), never to a pipe that closes when this
    returns. `stop_background()` stops it. Returns 0 when it's ready, 1 when it isn't."""
    import os
    import subprocess

    if port and _running_slug(port) == slug:
        print(f"The fake model for {slug} is already running on port {port}.", flush=True)
        print(f"{READY} http://127.0.0.1:{port}/v1", flush=True)
        return 0
    state.mkdir(parents=True, exist_ok=True)
    log = state / f"{slug}.log"
    detach = ({"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
              if os.name == "nt" else {"start_new_session": True})
    with open(log, "wb") as out:
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out,
                                stderr=subprocess.STDOUT, cwd=cwd,
                                env={**os.environ, "PYTHONUNBUFFERED": "1"}, **detach)
    deadline = time.monotonic() + timeout
    url, text = None, ""
    while url is None:
        text = log.read_text(errors="replace")
        ready = next((line for line in text.splitlines() if line.startswith(READY)), None)
        if ready:
            url = ready[len(READY):].split()[0]
        elif proc.poll() is not None:
            print(f"The fake model server for {slug} didn't start:\n{text.strip()}",
                  file=sys.stderr)
            return 1
        elif time.monotonic() > deadline:
            proc.kill()
            proc.wait()
            print(f"The fake model server for {slug} wasn't ready after {timeout:g} seconds, so "
                  f"I stopped it. What it printed:\n{text.strip()}", file=sys.stderr)
            return 1
        else:
            time.sleep(0.1)
    real_port = int(url.split("://", 1)[1].split("/", 1)[0].rsplit(":", 1)[1])
    if _running_slug(real_port) != slug:
        proc.kill()
        proc.wait()
        print(f"The fake model server for {slug} said it was ready on port {real_port}, but "
              f"nothing answered there, so I stopped it. What it printed:\n{text.strip()}",
              file=sys.stderr)
        return 1
    _state_file(state, real_port).write_text(json.dumps(
        {"pid": proc.pid, "slug": slug, "port": real_port, "log": str(log)}))
    stop = "uv run course fake-llm --stop" + (f" --port {real_port}" if real_port != PORT else "")
    print(f"Fake model server for {slug} running in the background (process {proc.pid}).",
          flush=True)
    print(f"  Its log: {log}", flush=True)
    print(f"  Stop it with:  {stop}", flush=True)
    print(f"{READY} {url}", flush=True)
    return 0


def stop_background(state: Path, port: int = PORT) -> int:
    """Stop the fake model that start_background() left running on `port`. Returns 0 when none
    is running any more (stopping one that already stopped is fine), 1 when one is running that
    --background didn't start (stop that one with Ctrl+C in its terminal)."""
    import os
    import signal

    file = _state_file(state, port)
    if not file.is_file():
        running = _running_slug(port)
        if running:
            print(f"The fake model for {running} on port {port} wasn't started with "
                  "--background: stop it with Ctrl+C in its terminal.", file=sys.stderr)
            return 1
        print(f"No fake model is running in the background on port {port}.")
        return 0
    info = json.loads(file.read_text())
    if _running_slug(port) == info["slug"]:
        try:
            os.kill(info["pid"], signal.SIGTERM)
        except OSError:
            pass
        deadline = time.monotonic() + 10
        while _running_slug(port) is not None and time.monotonic() < deadline:
            time.sleep(0.1)
        if _running_slug(port) is not None and hasattr(signal, "SIGKILL"):
            try:
                os.kill(info["pid"], signal.SIGKILL)
            except OSError:
                pass
        print(f"Stopped the fake model for {info['slug']} (port {port}).")
    else:
        print(f"The fake model for {info['slug']} on port {port} had already stopped.")
    file.unlink(missing_ok=True)
    return 0
