"""Trace every run"""

from _checks import (
    MODEL, TASK7, TASK_FEATURES, TRACING, Spans, call, course, desk_for, function, loaded, model,
    run_ticket,
)

from course.testing import expect, fail

FEATURES = TASK_FEATURES[7]
ROOT = "invoke_agent support-desk"


def attrs(span):
    return dict(span.attributes or {})


def roots(spans):
    return [s for s in spans if s.name == ROOT]


def close(a, b):
    return isinstance(a, (int, float)) and abs(a - b) < 1e-12


def test_usage_attributes():
    """usage_attributes() adds up the tokens, and the cost when every call has a price"""
    with course() as c, loaded(c) as m:
        usage = function(m.pipeline, "usage_attributes")
        calls = [{"model": MODEL, "prompt_tokens": 1000, "completion_tokens": 100},
                 {"model": MODEL, "prompt_tokens": 3000, "completion_tokens": 100}]
        got = call("usage_attributes(usage)", usage, calls)
        expect(isinstance(got, dict) and got.get("gen_ai.usage.input_tokens") == 4000
               and got.get("gen_ai.usage.output_tokens") == 200
               and close(got.get("desk.cost_usd"), 0.0017),
               f"usage_attributes() gave {got!r}; it should give gen_ai.usage.input_tokens 4000, "
               "gen_ai.usage.output_tokens 200 and desk.cost_usd 0.0017 (spent()).", see=TRACING)
        got = call("usage_attributes(usage)", usage, [*calls, {**calls[0], "model": "mystery"}])
        expect("desk.cost_usd" not in got, f"usage_attributes() gave desk.cost_usd "
               f"{got.get('desk.cost_usd')!r} though one call has no price: leave it out (a cost "
               "you can't know isn't zero).", see=TRACING)
        got = call("usage_attributes([])", usage, [])
        expect(got.get("gen_ai.usage.input_tokens") == 0 and close(got.get("desk.cost_usd"), 0.0),
               f"usage_attributes([]) gave {got!r}: no calls is 0 tokens and $0.", see=TRACING)


def test_one_trace_per_run():
    """a run is one invoke_agent span, with a chat span per model call and a span per tool"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        spans = Spans()
        desk = desk_for(m, client, FEATURES, tracer=spans.tracer)
        result = run_ticket(m, desk, "T-105")
        found = spans.all()
        top = roots(found)
        if len(top) != 1:
            fail(f"T-105's run made {len(top)} \"{ROOT}\" span(s); it should make one, around "
                 "the whole run (root_span() in run()).", see=TRACING)
        root = top[0]
        a = attrs(root)
        usage = result["usage"]
        want = {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "support-desk",
                "desk.ticket_id": "T-105", "desk.status": "done", "desk.calls": len(usage),
                "gen_ai.usage.input_tokens": sum(u["prompt_tokens"] for u in usage),
                "gen_ai.usage.output_tokens": sum(u["completion_tokens"] for u in usage)}
        wrong = {k: a.get(k) for k, v in want.items() if a.get(k) != v}
        expect(not wrong, f"T-105's run span has {wrong}, but it should have {want}: "
               "finish_span() sets what the run did.", see=TRACING)
        expect(close(a.get("desk.cost_usd"), m.pipeline.spent(usage)),
               f"T-105's run span has desk.cost_usd {a.get('desk.cost_usd')!r}; the run spent "
               f"{m.pipeline.spent(usage)!r}.", see=TRACING)
        chats = [s for s in found if s.name == f"chat {MODEL}"]
        expect(len(chats) == len(usage) and all(s.parent and s.parent.span_id ==
                                                root.context.span_id for s in chats),
               f"T-105's run made {len(usage)} model calls and {len(chats)} \"chat {MODEL}\" "
               "span(s) under its run span: ask() puts each call in its own span.", see=TRACING)
        expect([attrs(s).get("desk.role") for s in chats] == [u["role"] for u in usage]
               and all(attrs(s).get("gen_ai.usage.input_tokens") for s in chats),
               "Each chat span should say its role (desk.role) and its tokens "
               "(usage_attributes() of its one call).", see=TRACING)
        tools = [s.name for s in found if s.name.startswith("execute_tool ")]
        expect(tools == [f"execute_tool {s['tool']}" for s in result["steps"]],
               f"T-105's tool spans are {tools}; it should be one \"execute_tool <name>\" span per "
               "tool call, in order (use_tool()).", see=TRACING)


def test_a_resume_is_a_run_of_its_own():
    """the decision's run is its own span, counting only its own calls"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        spans = Spans()
        desk = desk_for(m, client, FEATURES, tracer=spans.tracer)
        first = run_ticket(m, desk, "T-101", requested_by="sam")
        pause = call("waiting_on(desk, 'T-101')", function(m.pipeline, "waiting_on"), desk, "T-101")
        call("decide(...)", m.pipeline.decide, desk, "T-101", pause["interrupt_id"],
             {"action": "approve", "reviewer": "kim"})
        top = roots(spans.all())
        if len(top) != 2:
            fail(f"T-101's first run and its approval made {len(top)} \"{ROOT}\" span(s); they "
                 "should make two: decide() resumes the thread in a run span of its own.",
                 see=TRACING)
        waited, resumed = (attrs(s) for s in top)
        expect(waited.get("desk.status") == "waiting" and waited.get("desk.calls") == len(first["usage"]),
               f"T-101's first run span has desk.status {waited.get('desk.status')!r} and "
               f"desk.calls {waited.get('desk.calls')!r}: it waited, after "
               f"{len(first['usage'])} calls.", see=TRACING)
        expect(resumed.get("desk.status") == "done" and resumed.get("desk.calls") == 0
               and resumed.get("gen_ai.usage.input_tokens") == 0
               and close(resumed.get("desk.cost_usd"), 0.0),
               f"The approval's run span has {resumed.get('desk.calls')!r} calls, "
               f"{resumed.get('gen_ai.usage.input_tokens')!r} input tokens and cost "
               f"{resumed.get('desk.cost_usd')!r}. That run asked the model nothing: count only "
               "the calls since `before`, so a ticket's cost isn't counted twice.", see=TRACING)


def test_no_trace_without_the_feature():
    """with "trace" off, or no tracer, the desk makes no spans and still works"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        spans = Spans()
        off = tuple(f for f in FEATURES if f != "trace")
        result = run_ticket(m, desk_for(m, client, off, tracer=spans.tracer), "T-105")
        expect(not spans.all(), "With \"trace\" off, the desk made spans: only a desk with "
               "\"trace\" on and a tracer traces (traced(desk)).", see=TRACING)
        expect(result["status"] == "done", "With \"trace\" off, T-105 should still run.", see=TASK7)
        result = run_ticket(m, desk_for(m, client, FEATURES), "T-104")
        expect(result["status"] == "done", "With no tracer, T-104 should still run.", see=TASK7)
