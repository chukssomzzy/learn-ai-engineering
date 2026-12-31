"""A streamed-response parser"""

import json

from _checks import TASK4, every_split, multiline_sse_event, solution, sse_bytes

from course.testing import call, expect, get_function


def _funcs():
    s = solution("stream.py")
    return get_function(s, "parse_sse"), get_function(s, "assemble")


def test_parse_sse_yields_parsed_json_the_literal_done_and_leaves_out_comments():
    """parse_sse() yields each data: line's parsed JSON, and "[DONE]" as a literal string.

    Never parsed as JSON, and nothing at all for a comment line."""
    parse_sse, _ = _funcs()
    raw = b": keep-alive\n\n" + sse_bytes([json.dumps({"a": 1}), json.dumps({"a": 2}), "[DONE]"])
    got = call(list, call(parse_sse, [raw]))
    expect(got == [{"a": 1}, {"a": 2}, "[DONE]"], f"parse_sse() gave {got!r}, but it should "
           "yield the two parsed objects, then the literal string \"[DONE]\" (not parsed as "
           "JSON), and nothing at all for the comment line.", see=TASK4)


def test_assemble_joins_text_deltas_in_order():
    """assemble() concatenates every delta's content, in order"""
    _, assemble = _funcs()
    events = [{"choices": [{"delta": {"content": "Hel"}}]},
             {"choices": [{"delta": {"content": "lo, "}}]},
             {"choices": [{"delta": {"content": "world!"}}]},
             {"choices": [{"delta": {}, "finish_reason": "stop"}]}]
    got = call(assemble, events)
    expect(got["text"] == "Hello, world!", f"assemble(...) gave text {got.get('text')!r}, but "
           "joining the content deltas in order should give 'Hello, world!'.", see=TASK4)
    expect(got["finish_reason"] == "stop", f"assemble(...) gave finish_reason "
           f"{got.get('finish_reason')!r}, but the last chunk's finish_reason ('stop') should "
           "win.", see=TASK4)


def test_assemble_survives_the_real_chunk_shapes():
    """assemble() doesn't crash on the real shapes a stream actually sends.

    A null-content first chunk, an empty delta carrying only the finish_reason, and a final
    usage chunk with no choices at all."""
    _, assemble = _funcs()
    events = [
        {"choices": [{"delta": {"role": "assistant", "content": None}}]},
        {"choices": [{"delta": {"content": "Hi"}}]},
        {"choices": [{"delta": {}, "finish_reason": "stop"}]},
        {"choices": [], "usage": {"total_tokens": 10}},
    ]
    got = call(assemble, events)
    expect(got["text"] == "Hi", f"assemble(...) gave text {got.get('text')!r} on those real "
           "chunk shapes (a null-content first chunk, an empty delta, a choiceless usage "
           "chunk), but it should be 'Hi'.", see=TASK4)
    expect(got["finish_reason"] == "stop", f"assemble(...) gave finish_reason "
           f"{got.get('finish_reason')!r}, but the usage chunk's lack of choices shouldn't "
           "erase the finish_reason the chunk before it carried.", see=TASK4)


def test_parse_sse_joins_a_multi_line_data_field():
    """several "data:" lines for one event are joined with "\\n" before parsing, not line by line.

    A pretty-printed payload, split wherever its own text has a line break."""
    parse_sse, _ = _funcs()
    obj = {"choices": [{"delta": {"content": "Hi"}}]}
    got = call(list, call(parse_sse, [multiline_sse_event(obj)]))
    expect(got == [obj], f"parse_sse() gave {got!r} for one event sent as several \"data:\" "
           f"lines, but joining them with \"\\n\" before parsing should give {[obj]!r}, the "
           "same as if it had arrived on one line.", see=TASK4)


def _tool_call_events():
    return [
        {"choices": [{"delta": {"tool_calls": [
            {"index": 0, "id": "call_1", "type": "function",
             "function": {"name": "get_time", "arguments": ""}}]}}]},
        {"choices": [{"delta": {"tool_calls": [
            {"index": 1, "id": "call_2", "type": "function",
             "function": {"name": "get_weather", "arguments": ""}}]}}]},
        {"choices": [{"delta": {"tool_calls": [
            {"index": 0, "function": {"arguments": '{"city":'}}]}}]},
        {"choices": [{"delta": {"tool_calls": [
            {"index": 1, "function": {"arguments": '{"c'}}]}}]},
        {"choices": [{"delta": {"tool_calls": [
            {"index": 0, "function": {"arguments": '"Lisbon"}'}}]}}]},
        {"choices": [{"delta": {"tool_calls": [
            {"index": 1, "function": {"arguments": 'ity":"Paris"}'}}]}}]},
        {"choices": [{"delta": {}, "finish_reason": "tool_calls"}]},
    ]


def test_assemble_reassembles_interleaved_tool_calls_by_index():
    """assemble() groups two interleaved tool calls' argument fragments by index, not by order"""
    _, assemble = _funcs()
    got = call(assemble, _tool_call_events())
    want = [{"id": "call_1", "name": "get_time", "arguments": '{"city":"Lisbon"}'},
           {"id": "call_2", "name": "get_weather", "arguments": '{"city":"Paris"}'}]
    expect(got["tool_calls"] == want, f"assemble(...) gave tool_calls {got.get('tool_calls')!r}, "
           f"but reassembling by index (not by the order fragments arrived in) should give "
           f"{want!r}.", see=TASK4)


def _run(parse_sse, assemble, chunks):
    """Consume parse_sse's generator and feed it to assemble, all in one call so a crash
    partway through parsing (e.g. a line decoded before it's whole) is caught as one failure."""
    return assemble(list(parse_sse(chunks)))


def test_parse_and_assemble_agree_at_every_possible_byte_split():
    """splitting the same SSE stream at every possible byte position never changes the result.

    Including a byte split landing inside a multi-line "data:" field."""
    parse_sse, assemble = _funcs()
    lines = [json.dumps(e) for e in _tool_call_events()] + ["[DONE]"]
    multiline = multiline_sse_event({"choices": [{"delta": {"content": "multi-line "}}]})
    raw = multiline + sse_bytes(lines)
    whole = call(_run, parse_sse, assemble, [raw])
    mismatches = []
    for chunks in every_split(raw):
        got = call(_run, parse_sse, assemble, chunks)
        if got != whole:
            mismatches.append((len(chunks[0]), got))
    at = mismatches[0][0] if mismatches else "?"
    got_val = mismatches[0][1] if mismatches else ""
    expect(not mismatches, f"Splitting the stream at byte {at} gave a different result "
           f"({got_val!r}) than reading it whole ({whole!r}). A real network split can land "
           "anywhere, including inside a multi-byte character: buffer bytes until you have a "
           "whole line before decoding.", see=TASK4)


def test_a_split_mid_multibyte_character_is_still_decoded_correctly():
    """a byte chunk boundary landing inside a multi-byte UTF-8 character still decodes correctly"""
    parse_sse, assemble = _funcs()
    event = {"choices": [{"delta": {"content": "café 日本語 😀"}}]}
    raw = sse_bytes([json.dumps(event), "[DONE]"])
    # Split one byte at a time through the whole stream: some of these land mid-character.
    mismatches = 0
    whole = call(_run, parse_sse, assemble, [raw])
    for i in range(len(raw) + 1):
        got = call(_run, parse_sse, assemble, [raw[:i], raw[i:]])
        if got != whole:
            mismatches += 1
    expect(mismatches == 0, f"{mismatches} of {len(raw) + 1} byte-split points broke on "
           "'café 日本語 😀' -- a multi-byte character split across two chunks must still "
           "decode to the same text once the whole line has arrived.", see=TASK4)
