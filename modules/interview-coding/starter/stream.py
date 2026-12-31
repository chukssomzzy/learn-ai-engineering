"""Task 4: a streamed-response parser.

Every model call you've made since llm-first-call has gone through someone else's streaming
client. This is what's inside one: server-sent events, arriving as raw bytes that don't care
where a line (or a character) ends, carrying a chat reply's text a piece at a time -- and, since
llm-tool-calling, a tool call's arguments a fragment at a time, tagged by which call they belong
to, not necessarily in order.

A real stream (and the course's fake model server, which sends exactly this) is one
`data: {chunk}` event per chunk, in this order:

1. A first chunk whose delta is `{"role": "assistant", "content": ""}` -- or `"content": null`
   if the reply turns out to have no text at all.
2. Text, in word-sized `{"content": "..."}` deltas (or `{"refusal": "..."}` for a refusal).
3. Each tool call: first a delta with `"index"`, `"id"` and `"function": {"name", "arguments":
   ""}`, then more deltas carrying only `"index"` and a fragment of `"function.arguments"`.
4. A last chunk with an empty delta and the `finish_reason`.
5. If the request asked for usage, one more chunk, with `"choices": []` and the `usage` (every
   earlier chunk's `"usage"` is `null`).
6. `data: [DONE]`.

Check your work with: uv run course check interview-coding
"""

import json
from collections.abc import Iterator


def parse_sse(byte_chunks) -> Iterator[dict | str]:
    """A generator: `byte_chunks` is an iterable of bytes, one real network stream's bytes,
    however they happen to be split into pieces -- mid-line, mid-JSON-object, even
    mid-UTF-8-character (a multi-byte character's bytes can land in two different chunks).
    Yields, in order, one parsed event per complete SSE message in the stream:

    - a `data:` line (or several in a row, SSE's way of sending a multi-line payload, joined
      with "\\n" before parsing) holding a JSON object becomes that object, parsed;
    - a `data: [DONE]` line becomes the literal string "[DONE]" (not parsed as JSON);
    - a line starting with ":" (an SSE comment, used for keep-alives) is ignored, and so is any
      blank line that doesn't end a pending event.

    Never decode a byte chunk on its own: buffer bytes until you have a complete line (one that
    ends in a newline) before decoding anything as text, so a character split across two chunks
    is never read as two broken halves.
    """
    raise NotImplementedError


def assemble(events: list) -> dict:
    """Builds the final message from parse_sse()'s events (ignoring "[DONE]"): {"text": str,
    "tool_calls": [{"id", "name", "arguments"}, ...], "finish_reason": str | None}.

    - `text` is every delta's content, concatenated in order.
    - Each streamed tool call arrives as several deltas, each tagged with an "index" (see this
      file's own module docstring for the chunk shapes): the first delta for an index carries
      its "id" and "function.name"; every delta for that index, including the first, adds to
      "function.arguments" (a fragment of a JSON string, which only parses once every fragment
      for that index has arrived). Two tool calls' deltas can interleave -- index 0, then index
      1, then index 0 again -- so reassemble by index, not by arrival order. The returned
      "tool_calls" list is sorted by index.
    - `finish_reason` is the last one seen (a real stream only sends it once, on the last chunk).
    """
    raise NotImplementedError
