"""Trace the agent, and a team"""

import json

from _checks import (EXPORTER, MODEL, SPANS, TASK3, TEAM, UNLIMITED, Memory, call, expect, fake,
                     leashed_run, open_desk, ops, scratch, short, usage)

T101_TOOLS = ["get_ticket", "search_kb", "lookup_order", "issue_refund", "send_reply"]


def task3(module, name, *args, **kwargs):
    return call(module, name, *args, task="Task 3", see=SPANS, **kwargs)


def test_usage_attributes():
    """usage_attributes() adds up a list of calls' tokens, and their cost when it's known"""
    module = ops()
    got = task3(module, "usage_attributes", [usage(1500, 25), usage(700, 60)])
    want_cost = (2200 * 0.30 + 85 * 2.50) / 1e6
    expect(got.get("gen_ai.usage.input_tokens") == 2200 and got.get("gen_ai.usage.output_tokens") == 85,
           f"usage_attributes() of two calls (1500 + 700 prompt, 25 + 60 completion tokens) gave "
           f"{got!r}; expected gen_ai.usage.input_tokens 2200 and gen_ai.usage.output_tokens 85.",
           see=SPANS)
    expect(abs((got.get("desk.cost_usd") or 0) - want_cost) < 1e-12,
           f"usage_attributes()'s desk.cost_usd was {got.get('desk.cost_usd')!r}; expected {want_cost}, "
           "the two calls' cost() added up.", see=SPANS)
    got = task3(module, "usage_attributes", [usage(1500, 25), usage(700, 60, model="llama3.2:3b")])
    expect("desk.cost_usd" not in got and got.get("gen_ai.usage.input_tokens") == 2200,
           f"With one call to a model with no price, usage_attributes() gave {got!r}; leave "
           "desk.cost_usd out (a span attribute can't be None), and keep the tokens.", see=SPANS)


def chain(memory, root):
    return [(s["name"], s["kind"]) for s in memory.children(root)]


def test_one_run_is_one_tree():
    """A run is one invoke_agent span, with a chat span per model call and an execute_tool span per tool call"""
    module = ops()
    memory = Memory()
    with fake() as (llm, client):
        result, _ = leashed_run(module, client, "T-101", budget=module.BUDGET, memory=memory,
                                task="Task 3", see=TASK3)
    roots = memory.roots()
    names = [s["name"] for s in roots]
    expect(len(roots) == 1 and names == ["invoke_agent support-desk"],
           f"One run of T-101 made {len(roots)} root span(s): {names}. Expected one, named "
           "\"invoke_agent support-desk\" ({gen_ai.operation.name} {gen_ai.agent.name}), with every "
           "other span inside it: open it in run(), around agent.run_ticket().", see=SPANS)
    root = roots[0]
    expect(root["kind"] == "INTERNAL",
           f"invoke_agent support-desk is a {root['kind']} span; the conventions make an agent run "
           "in your own process INTERNAL (the default kind).", see=SPANS)
    attributes = root["attributes"]
    want = {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "support-desk",
            "desk.ticket_id": "T-101", "gen_ai.usage.input_tokens": sum(u["prompt_tokens"] for u in result["usage"]),
            "gen_ai.usage.output_tokens": sum(u["completion_tokens"] for u in result["usage"]),
            "desk.calls": 5, "desk.steps": 5, "desk.stopped": ""}
    wrong = {k: attributes.get(k) for k, v in want.items() if attributes.get(k) != v}
    expect(not wrong,
           f"invoke_agent support-desk's attributes {short(wrong)} should be "
           f"{short({k: want[k] for k in wrong})}: the run's whole usage, calls and how it ended "
           "(\"\" when it finished by itself), and desk.steps, the tool calls it made.", see=SPANS)
    expect(abs(attributes.get("desk.cost_usd", 0) - result["spent"]["usd"]) < 1e-12,
           f"invoke_agent support-desk's desk.cost_usd is {attributes.get('desk.cost_usd')!r}; "
           f"expected the run's spent()[\"usd\"], {result['spent']['usd']}.", see=SPANS)
    expected = []
    for tool in T101_TOOLS:
        expected += [(f"chat {MODEL}", "CLIENT"), (f"execute_tool {tool}", "INTERNAL")]
    got = chain(memory, root)
    expect(got == expected,
           f"Under invoke_agent support-desk I found {got}; expected a chat span (CLIENT) around "
           "each model call, in agent_step(), and an execute_tool span (INTERNAL) around each tool "
           f"call, in run_calls(), in order: {expected}.", see=SPANS)
    children = memory.children(root)
    chats = [s for s in children if s["kind"] == "CLIENT"]
    for span, entry in zip(chats, result["usage"]):
        a = span["attributes"]
        expect(a.get("gen_ai.operation.name") == "chat" and a.get("gen_ai.request.model") == MODEL
               and a.get("gen_ai.usage.input_tokens") == entry["prompt_tokens"]
               and a.get("gen_ai.usage.output_tokens") == entry["completion_tokens"]
               and "gen_ai.provider.name" in a,
               f"A chat span's attributes were {short(a)}; each needs gen_ai.operation.name \"chat\", "
               "gen_ai.provider.name, gen_ai.request.model, and its own call's tokens "
               "(usage_attributes() of the node's update[\"usage\"]).", see=SPANS)
    tools = [s for s in children if s["kind"] == "INTERNAL"]
    for span, tool in zip(tools, T101_TOOLS):
        a = span["attributes"]
        want = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": tool,
                "gen_ai.tool.type": "function"}
        wrong = {k: a.get(k) for k, v in want.items() if a.get(k) != v}
        expect(not wrong,
               f"{span['name']}'s attributes {short(wrong)} should be {short({k: want[k] for k in wrong})}: "
               "the tool's name and type \"function\".", see=SPANS)
    ids = [s["attributes"].get("gen_ai.tool.call.id") for s in tools]
    expect(all(isinstance(i, str) and i for i in ids) and len(set(ids)) == len(ids),
           f"The execute_tool spans' gen_ai.tool.call.id values were {ids}; each should be the id the "
           "model gave that call (call[\"id\"]), which links the span to the tool message.", see=SPANS)


def test_a_stopped_run_says_so_in_its_trace():
    """A run stopped at a loop says so on its root span, and the wrap-up calls no model"""
    module = ops()
    memory = Memory()
    with fake() as (llm, client):
        leashed_run(module, client, "T-113", budget=UNLIMITED, memory=memory, task="Task 3", see=TASK3)
    roots = memory.roots()
    expect(len(roots) == 1, f"One run of T-113 made {len(roots)} root span(s); expected one.", see=SPANS)
    attributes = roots[0]["attributes"]
    expect(attributes.get("desk.stopped") == "loop" and attributes.get("desk.calls") == 4,
           f"T-113's root span has desk.stopped {attributes.get('desk.stopped')!r} and desk.calls "
           f"{attributes.get('desk.calls')!r}; expected 'loop' and 4. A dashboard finds runaway runs "
           "by that attribute.", see=SPANS)
    chats = [s for s in memory.children(roots[0]) if s["kind"] == "CLIENT"]
    expect(len(chats) == 4,
           f"T-113's trace has {len(chats)} chat span(s); expected 4, one per model call. The wrap-up "
           "calls no model, so it gets no chat span: open the chat span after the checks in "
           "agent_step(), around node(state) only.", see=SPANS)


def test_your_exporter_writes_json_lines():
    """setup_tracing() writes each span to the traces file, one JSON line each, and never overwrites it"""
    module = ops()
    folder = scratch("a3-traces-")
    path = folder / "traces.jsonl"
    path.write_text('{"name": "an older span"}\n')
    provider = call(module, "setup_tracing", path, task="Task 3", see=EXPORTER)
    resource = getattr(getattr(provider, "resource", None), "attributes", {})
    expect(resource.get("service.name") == "support-desk",
           f"setup_tracing()'s provider has service.name {resource.get('service.name')!r}; give it "
           "Resource.create({\"service.name\": SERVICE}).", see=EXPORTER)
    with fake() as (llm, client):
        call(module, "run", open_desk(), client, MODEL, "T-105", provider.get_tracer("check"),
             budget=module.BUDGET, task="Task 3", see=EXPORTER)
    provider.shutdown()
    lines = path.read_text().splitlines()
    expect(lines[:1] == ['{"name": "an older span"}'],
           "The traces file lost what was in it before: open it in append mode (\"a\") and never "
           "overwrite it.", see=EXPORTER)
    try:
        records = [json.loads(line) for line in lines[1:]]
    except ValueError:
        records = None
    expect(records is not None and len(records) >= 7,
           f"After one run of T-105 (3 model calls, 3 tool calls, 1 root), the traces file had "
           f"{len(lines) - 1} new line(s) that {'are' if records is not None else 'are not all'} "
           "JSON; expected 7 or more, one json.dumps(span_record(span)) per line. Is setup_tracing() "
           "adding a SimpleSpanProcessor(JsonlExporter(traces))?", see=EXPORTER)
    root = next((r for r in records if r.get("parent_id") is None), None)
    keys = {"name", "trace_id", "span_id", "parent_id", "kind", "start", "ms", "status", "attributes"}
    expect(root is not None and keys <= set(root) and root["name"] == "invoke_agent support-desk",
           f"The root span's line was {short(root)}; expected module 45's shape, with the keys "
           f"{sorted(keys)} and parent_id None for the root.", see=EXPORTER)
    expect(isinstance(root["trace_id"], str) and len(root["trace_id"]) == 32
           and all(r.get("trace_id") == root["trace_id"] for r in records),
           "Each line's trace_id should be the same 32-character hex id for the whole run "
           "(format(span.context.trace_id, \"032x\")).", see=EXPORTER)
    expect(0 < root["ms"] < 60_000 and root["attributes"].get("desk.ticket_id") == "T-105",
           f"The root span's ms was {root['ms']!r}: (end_time - start_time) / 1_000_000, the times "
           "being in nanoseconds.", see=EXPORTER)


def test_a_team_is_one_tree_with_a_span_per_agent():
    """The team's run is an invoke_workflow span, with a span per agent inside it"""
    module = ops()
    memory = Memory()
    with fake() as (llm, client):
        result = call(module, "run_team", open_desk(), client, MODEL, "T-101", memory.tracer,
                      task="Task 3", see=TEAM)
    roots = memory.roots()
    expect([r["name"] for r in roots] == ["invoke_workflow support-team"],
           f"The team's run made root span(s) {[r['name'] for r in roots]}; expected one, "
           "\"invoke_workflow support-team\": the team's graph, not a model, picks who works next.",
           see=TEAM)
    root = roots[0]
    a = root["attributes"]
    expect(a.get("gen_ai.operation.name") == "invoke_workflow" and a.get("gen_ai.agent.name") == "support-team"
           and a.get("desk.calls") == result["calls"],
           f"invoke_workflow support-team's attributes were {short(a)}; expected gen_ai.operation.name "
           "\"invoke_workflow\", gen_ai.agent.name \"support-team\" and desk.calls.", see=TEAM)
    got = [s["name"] for s in memory.children(root)]
    want = [f"chat {MODEL}", "invoke_agent researcher", f"chat {MODEL}", "invoke_agent refunder"]
    expect(got == want,
           f"Under invoke_workflow support-team I found {got}; expected {want}: the supervisor's "
           "call in a chat span, and each worker in an invoke_agent span named after it, from "
           "team_wrap().", see=TEAM)
    chats = [s["attributes"] for s in memory.children(root) if s["name"].startswith("chat")]
    expect(all(c.get("gen_ai.operation.name") == "chat" and c.get("gen_ai.request.model") == MODEL
               and "gen_ai.provider.name" in c for c in chats),
           f"The supervisor's chat spans have {short(chats)}; like every chat span, each needs "
           "gen_ai.operation.name \"chat\", gen_ai.provider.name and gen_ai.request.model.", see=TEAM)
    workers = [s for s in memory.children(root) if s["name"].startswith("invoke_agent")]
    total = sum(s["attributes"].get("gen_ai.usage.input_tokens", 0) for s in memory.children(root))
    expect(all(s["attributes"].get("gen_ai.agent.name") == s["name"].split()[-1] for s in workers)
           and total == a.get("gen_ai.usage.input_tokens"),
           "Each worker's span needs gen_ai.agent.name (its own name), and the children's input "
           f"tokens should add up to the root's: {total} against {a.get('gen_ai.usage.input_tokens')}.",
           see=TEAM)
