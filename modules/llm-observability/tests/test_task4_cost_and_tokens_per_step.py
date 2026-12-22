"""Cost and tokens per step"""

import json
import tempfile
from pathlib import Path

from _checks import (CHAT_SPAN, COST, EMBED_SPAN, OWN, PASTA, TASK4, UNDO, expect, fail, observe,
                     run, short, traced_run)

FIELDS = {"name", "trace_id", "span_id", "parent_id", "kind", "start", "ms", "status", "attributes"}


def written(questions=(UNDO, PASTA)):
    """Your code's traces.jsonl, after asking these questions."""
    module = observe()
    path = Path(tempfile.mkdtemp(prefix="obs-jsonl-")) / "traces.jsonl"
    results, memory, _ = traced_run(module, list(questions), traces=path, task="Task 4", see=TASK4)
    if not path.is_file():
        fail("After two questions there's no traces file. In setup_tracing(), add "
             "provider.add_span_processor(SimpleSpanProcessor(JsonlExporter(traces))), and in "
             "JsonlExporter.export(), open self.path with \"a\" (add to the end) and write one line "
             "per span.", see=OWN)
    lines = [line for line in path.read_text().splitlines() if line.strip()]
    spans = []
    for n, line in enumerate(lines, 1):
        try:
            spans.append(json.loads(line))
        except ValueError:
            fail(f"Line {n} of the traces file isn't one JSON object: {line[:120]!r}. Write "
                 "json.dumps(span_record(span)) and then \"\\n\", one span per line.", see=OWN)
    return module, results, memory, spans


def test_cost_from_the_price_table():
    """cost() prices tokens per million, and gives None for an unknown model"""
    module = observe()
    for args, want in ((("course-model", 1_000_000, 0), 0.30), (("course-model", 0, 1_000_000), 2.50),
                       (("gemini-3.5-flash-lite", 1180, 62), (1180 * 0.30 + 62 * 2.50) / 1e6),
                       (("models/gemini-3.5-flash-lite", 1000, 0), 0.0003)):
        got = run(module, "cost", *args, task="Task 4", see=TASK4)
        expect(isinstance(got, (int, float)) and abs(got - want) < 1e-12,
               f"cost{args} should be {want:.6g} dollars, but gave {short(got)}. PRICES holds "
               "dollars per MILLION tokens: (input_tokens * input_price + output_tokens * "
               "output_price) / 1_000_000." + (" Gemini may name a model \"models/...\": take that "
               "off with model.removeprefix(\"models/\")." if args[0].startswith("models/") else ""),
               see=COST)
    got = run(module, "cost", "some-other-model", 10, 10, task="Task 4", see=TASK4)
    expect(got is None,
           f"cost() for a model PRICES doesn't have should give back None (unknown), not "
           f"{short(got)}: a made-up 0 would look free.", see=COST)


def test_every_span_is_a_line_of_json():
    """each span is written to traces.jsonl as one JSON line"""
    module, _, memory, spans = written()
    expect(len(spans) == len(memory.spans),
           f"Two questions made {len(memory.spans)} spans, but the traces file has {len(spans)} "
           "lines. export() gets a list of spans: write a line for each one, and add to the file "
           "(\"a\"), never overwrite it (\"w\").", see=OWN)
    missing = FIELDS - set(spans[0])
    expect(not missing,
           f"Each line should have {sorted(FIELDS)}; this one has no {sorted(missing)}. See "
           "span_record() in the lesson.", see=OWN)
    by_id = {s["span_id"]: s for s in spans}
    asks = [s for s in spans if s["name"] == "ask"]
    expect(len(asks) == 2 and all(a["parent_id"] is None for a in asks),
           "In the file, the two ask spans should have \"parent_id\": null (None).", see=OWN)
    for span in spans:
        if span["name"] != "ask":
            expect(span["parent_id"] in by_id and by_id[span["parent_id"]]["name"] == "ask",
                   f"The {span['name']!r} line's parent_id {span['parent_id']!r} isn't an ask "
                   "span's span_id. Write both the same way: format(span.context.span_id, \"016x\") "
                   "and format(span.parent.span_id, \"016x\").", see=OWN)
    ids_ok = all(isinstance(s["trace_id"], str) and len(s["trace_id"]) == 32
                 and isinstance(s["span_id"], str) and len(s["span_id"]) == 16 for s in spans)
    expect(ids_ok,
           f"trace_id should be 32 hex digits and span_id 16, as text, like "
           f"format(span.context.trace_id, \"032x\"); I found {spans[0]['trace_id']!r} and "
           f"{spans[0]['span_id']!r}.", see=OWN)
    chat = next((s for s in spans if s["name"] == CHAT_SPAN), None)
    expect(chat and chat["kind"] == "CLIENT" and chat["status"] in ("UNSET", "OK"),
           "The chat line should have \"kind\": \"CLIENT\" (span.kind.name) and \"status\": "
           "\"UNSET\" (span.status.status_code.name).", see=OWN)
    memory_chat = memory.named(CHAT_SPAN)[0]
    expect(isinstance(chat["ms"], (int, float)) and abs(chat["ms"] - memory_chat["ms"]) < 0.01,
           f"The chat line's \"ms\" is {chat['ms']!r}, but the span took {memory_chat['ms']:.3f} ms. "
           "start_time and end_time are in nanoseconds: (end - start) / 1_000_000.", see=OWN)


def test_tokens_and_cost_on_the_model_spans():
    """the chat span carries its cost, and the embedding span its tokens"""
    module, _, _, spans = written((UNDO,))
    chat = next(s for s in spans if s["name"] == CHAT_SPAN)
    want = (1180 * 0.30 + 62 * 2.50) / 1e6
    got = chat["attributes"].get("assistant.cost_usd")
    expect(isinstance(got, (int, float)) and abs(got - want) < 1e-9,
           f"The chat span should carry assistant.cost_usd = cost(model, 1180, 62) = {want:.6f}; "
           f"it has {short(got)}. In call_model(), after the tokens, add it with "
           "span.set_attribute(\"assistant.cost_usd\", price) when cost() isn't None.", see=COST)
    embed = next(s for s in spans if s["name"] == EMBED_SPAN)
    tokens = embed["attributes"].get("gen_ai.usage.input_tokens")
    expect(isinstance(tokens, int) and tokens > 0,
           "The embedding span has no gen_ai.usage.input_tokens. The fake reports them in the "
           "embeddings reply's usage, which assistant.embed() throws away: in your assistant.py, "
           "after `data = ...`, read response.json().get(\"usage\") and set the tokens on "
           "trace.get_current_span().", see=COST)
    expect("assistant.cost_usd" not in embed["attributes"],
           f"Only the chat span gets assistant.cost_usd, but your embedding span has one too "
           f"({short(embed['attributes'].get('assistant.cost_usd'))}). "
           "This module leaves the embedding's cost out (see Tokens and cost): take it off, and "
           "the summary's cost is the chat call's alone.", see=COST)


def test_one_summary_row_per_question():
    """summary() gives one row per question, with its time, tokens and cost"""
    module, _, _, spans = written((UNDO, PASTA))
    rows = run(module, "summary", spans, task="Task 4", see=TASK4)
    expect(isinstance(rows, list) and len(rows) == 2,
           f"Two questions should give two rows, one per trace (group the spans by trace_id), "
           f"but summary() gave {short(rows)}.", see=COST)
    keys = {"question", "ms", "embed_tokens", "input_tokens", "output_tokens", "cost"}
    expect(all(isinstance(r, dict) and keys <= set(r) for r in rows),
           f"Each row is a dictionary with {sorted(keys)}; the first is {short(rows[0])}.", see=COST)
    undo, pasta = rows
    expect(undo["question"] == UNDO and pasta["question"] == PASTA,
           f"The rows should come in the order the questions were asked, with the question from the "
           f"ask span's assistant.question: I got {undo['question']!r}, then {pasta['question']!r}.",
           see=COST)
    root = next(s for s in spans if s["name"] == "ask")
    expect(abs(undo["ms"] - root["ms"]) < 0.01,
           f"A row's ms is the whole question's time, its ask span's ms ({root['ms']:.2f}); it has "
           f"{undo['ms']!r}.", see=COST)
    expect((undo["input_tokens"], undo["output_tokens"]) == (1180, 62) and undo["embed_tokens"] > 0,
           f"The undo row should add up 1180 input and 62 output tokens (the chat span) and the "
           f"embedding's tokens; it has {undo['input_tokens']}, {undo['output_tokens']} and "
           f"{undo['embed_tokens']}.", see=COST)
    expect(abs((undo["cost"] or 0) - (1180 * 0.30 + 62 * 2.50) / 1e6) < 1e-9,
           f"The undo row's cost should be the sum of its spans' assistant.cost_usd, 0.000509; it "
           f"has {undo['cost']!r}.", see=COST)
    expect(pasta["input_tokens"] == 0 and pasta["cost"] is None,
           "\"I don't know\" never calls the model: its row has 0 chat tokens and no cost (None).",
           see=COST)
