"""Trace every answer"""

from _checks import (
    DEEP, PIZZA, TASK7, TRACING, UNDO, Spans, ask, close, function, pipeline, predict_always, run,
    session,
)

from course.testing import fail

UNDO_USAGE = (1190, 70)  # the fake's usage for the undo question's structured answer


def test_usage_attributes():
    """usage_attributes() names the model, its tokens and the cost"""
    module = pipeline()
    got = run("usage_attributes(\"course-model\", usage)", function(module, "usage_attributes"),
              "course-model", {"prompt_tokens": 1000, "completion_tokens": 200, "total_tokens": 1200})
    want = {"gen_ai.request.model": "course-model", "gen_ai.usage.input_tokens": 1000,
            "gen_ai.usage.output_tokens": 200}
    if not isinstance(got, dict):
        fail(f"usage_attributes() gave back {got!r:.100}, but it should give back a dictionary of "
             "span attributes.", see=TASK7)
    for name, value in want.items():
        if got.get(name) != value:
            fail(f"usage_attributes(\"course-model\", {{\"prompt_tokens\": 1000, "
                 f"\"completion_tokens\": 200, ...}}) has {name} = {got.get(name)!r}, but it should "
                 f"be {value!r}: the OpenTelemetry names for the model and its input and output "
                 "tokens.", see=TRACING)
    if not close(got.get("assistant.cost_usd"), (1000 * 0.10 + 200 * 0.40) / 1e6, 1e-12):
        fail(f"usage_attributes()'s assistant.cost_usd is {got.get('assistant.cost_usd')!r}, but "
             "1000 input and 200 output tokens of course-model cost $0.00018: use cost(model, "
             "usage), given.", see=TRACING)
    other = run("usage_attributes(\"another-model\", usage)", function(module, "usage_attributes"),
                "another-model", {"prompt_tokens": 10, "completion_tokens": 2})
    if "assistant.cost_usd" in other:
        fail("For a model PRICES doesn't have, cost() gives None, and a span attribute can't be "
             "None: leave assistant.cost_usd out.", see=TRACING)


def test_answer_spans():
    """answer() with "trace" makes an answer span, with a child span for each step"""
    module = pipeline()
    spans = Spans()
    with session() as bits:
        ask(module, bits, UNDO, ("structured", "route", "trace"),
            predict_always("git-undo", 0.77), tracer=spans.tracer)
    roots = [s for s in spans.all() if s.parent is None]
    if [s.name for s in roots] != ["answer"]:
        fail(f"One answer should make one trace, whose top span is \"answer\", but the spans "
             f"without a parent are {[s.name for s in roots]}. Open "
             "tracer.start_as_current_span(\"answer\") around everything answer() does.",
             see=TRACING)
    kids = spans.children(roots[0])
    if kids != ["route", "retrieve", "generate"]:
        fail(f"The answer span's children are {kids}, but with route on they should be "
             "route, retrieve and generate, in that order: open each inside the answer "
             "span, around its step.", see=TRACING)
    route = spans.named("route")[0].attributes
    if route.get("route.lesson") != "git-undo" or not close(route.get("route.confidence"), 0.77):
        fail(f"The route span's attributes are {dict(route)}: it should have route.lesson and "
             "route.confidence, the router's pick.", see=TRACING)
    top = spans.named("retrieve")[0].attributes.get("retrieve.top_score")
    if not close(top, 0.7962, 0.001):
        fail(f"The retrieve span's retrieve.top_score is {top!r}, but the best chunk's real score "
             "is about 0.796.", see=TRACING)
    generate = spans.named("generate")[0].attributes
    if (generate.get("gen_ai.usage.input_tokens"), generate.get("gen_ai.usage.output_tokens")) != UNDO_USAGE:
        fail(f"The generate span's attributes are {dict(generate)}: they should be "
             "usage_attributes() of the reply's model and usage (1190 input and 70 output "
             "tokens).", see=TRACING)


def test_tools_span_and_no_trace_without_the_feature():
    """a deep answer has a tools span; without "trace", or off-topic, nothing more is recorded"""
    module = pipeline()
    spans = Spans()
    with session() as bits:
        ask(module, bits, DEEP, ("structured", "tools", "trace"), tracer=spans.tracer, deep=True)
        answer = spans.named("answer")
        if not answer or spans.children(answer[0]) != ["retrieve", "tools", "generate"]:
            fail("For a deep question with \"tools\" and \"trace\", the answer span's children "
                 f"should be retrieve, tools and generate, but they are "
                 f"{spans.children(answer[0]) if answer else '(no answer span)'}.", see=TRACING)
        spans.memory.clear()
        ask(module, bits, UNDO, ("structured",), tracer=spans.tracer)
        if spans.all():
            fail("Without \"trace\" in features, answer() recorded spans anyway. Use the tracer "
                 "only when \"trace\" is on: otherwise trace.NoOpTracer(), whose spans record "
                 "nothing.", see=TRACING)
        ask(module, bits, PIZZA, ("structured", "trace"), tracer=spans.tracer)
        if [s.name for s in spans.all()] != ["retrieve", "answer"]:
            fail(f"An off-topic question asks no model, so its trace is the answer span and its "
                 f"retrieve span, nothing more, but it recorded {[s.name for s in spans.all()]}.",
                 see=TRACING)
