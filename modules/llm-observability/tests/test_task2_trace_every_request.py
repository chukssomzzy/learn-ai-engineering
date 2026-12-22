"""Trace every request"""

from _checks import (CHAT_SPAN, EMBED, EMBED_SPAN, ERRORS, FUNCTIONS_SECTION, GENAI, MODEL, PARTS,
                     PASTA, PRIVACY,
                     SERVICE, SPANS, TASK2, UNDO, ask_error, expect, fail, observe, run, short,
                     traced_run)


def undo_trace():
    module = observe()
    results, memory, _ = traced_run(module, [UNDO])
    return module, results[0], memory


def test_gen_ai_attributes():
    """gen_ai_attributes() gives the operation, the provider and the model"""
    module = observe()
    got = run(module, "gen_ai_attributes", "chat", "gemini-3.5-flash-lite",
              "https://generativelanguage.googleapis.com/v1beta/openai/", task="Task 2", see=TASK2)
    want = {"gen_ai.operation.name": "chat", "gen_ai.provider.name": "gcp.gemini",
            "gen_ai.request.model": "gemini-3.5-flash-lite"}
    expect(isinstance(got, dict) and got == want,
           f"gen_ai_attributes(\"chat\", \"gemini-3.5-flash-lite\", <Gemini's URL>) should give back "
           f"{want}, but gave {short(got)}. The provider's name comes from the given "
           "provider_name(base_url).", see=GENAI)


def test_spans_have_a_resource_with_the_service_name():
    """the provider's resource names the service"""
    module, _, memory = undo_trace()
    expect(memory.spans,
           "Your ask() made no spans on the tracer it was given. Use that tracer, "
           "`with tracer.start_as_current_span(\"ask\") as span:`, not trace.get_tracer(): the "
           "checks (and main()) pass ask() the one from your provider.", see=SPANS)
    name = memory.spans[0]["resource"].get("service.name")
    expect(name == SERVICE,
           f"Your spans' resource says service.name is {name!r}, not {SERVICE!r} (SERVICE). Build "
           "the provider with TracerProvider(resource=Resource.create({\"service.name\": "
           "SERVICE})).", see=PARTS)


def test_one_ask_span_with_three_steps_under_it():
    """one root span, ask, with the embedding, retrieve and chat spans under it, in order"""
    module, result, memory = undo_trace()
    roots = memory.roots()
    names = [s["name"] for s in memory.spans]
    expect(len(roots) == 1 and roots[0]["name"] == "ask",
           f"One question should make one trace with one root span, \"ask\". The spans with no "
           f"parent were {[r['name'] for r in roots]} (all spans: {names}). Open the ask span in "
           "ask() around everything else, so the other spans start inside it.", see=SPANS)
    children = [s["name"] for s in memory.children(roots[0])]
    expect(children == [EMBED_SPAN, "retrieve", CHAT_SPAN],
           f"Under ask, I expected three spans, in order: {[EMBED_SPAN, 'retrieve', CHAT_SPAN]}. "
           f"I found {children}. Each step opens its own span with "
           "tracer.start_as_current_span(...), named f\"embeddings {model}\", \"retrieve\" and "
           "f\"chat {model}\", from the model in settings.", see=SPANS)
    expect(len({s["trace_id"] for s in memory.spans}) == 1,
           "The spans of one question are in more than one trace: start every step's span inside "
           "the ask span's `with` block.", see=SPANS)
    expect(result.get("citations") == ["git-undo#8", "git-undo#9"],
           f"ask(\"{UNDO}\") should still answer like assistant.answer(), citing ['git-undo#8', "
           f"'git-undo#9'], but its citations were {result.get('citations')!r}.", see=TASK2)


def test_retrieve_uses_k_and_says_what_it_found():
    """ask() retrieves k chunks, and the retrieve span records k, the top score and the ids"""
    module = observe()
    results, memory, _ = traced_run(module, [UNDO], k=2)
    ids = [chunk["id"] for chunk in results[0].get("chunks") or []]
    expect(len(ids) == 2,
           f"ask(..., k=2) should retrieve 2 chunks, but its result has {len(ids)}. Pass ask()'s "
           "own `k` parameter to retrieve(), not the constant K: the checks, and Task 7, call "
           "ask() with other values.", see=FUNCTIONS_SECTION)
    retrieve = memory.named("retrieve")
    expect(retrieve, "There's no span named \"retrieve\".", see=SPANS)
    a = retrieve[0]["attributes"]
    expect(a.get("assistant.k") == 2,
           f"The retrieve span should carry assistant.k, the k it was given (2 here); it has "
           f"{a.get('assistant.k')!r}.", see=TASK2)
    expect(list(a.get("assistant.chunk_ids") or []) == ids,
           f"The retrieve span's assistant.chunk_ids should be the ids of the chunks retrieved, "
           f"{ids}, best first; it has {a.get('assistant.chunk_ids')!r}.", see=TASK2)
    top = a.get("assistant.top_score")
    expect(isinstance(top, float) and abs(top - results[0]["chunks"][0]["score"]) < 1e-9,
           f"The retrieve span's assistant.top_score should be the best chunk's score, "
           f"{results[0]['chunks'][0]['score']:.3f}; it has {short(top)}.", see=TASK2)


def test_model_calls_carry_the_genai_attributes():
    """the chat span is a CLIENT span with the GenAI attributes and the tokens used"""
    _, _, memory = undo_trace()
    chat = memory.named(CHAT_SPAN)
    expect(chat, f"There's no span named {CHAT_SPAN!r}.", see=SPANS)
    chat = chat[0]
    expect(chat["kind"] == "CLIENT",
           f"The chat span's kind is {chat['kind']}: a call to another service is a CLIENT span. "
           "Pass kind=SpanKind.CLIENT to start_as_current_span().", see=GENAI)
    a = chat["attributes"]
    want = {"gen_ai.operation.name": "chat", "gen_ai.request.model": MODEL,
            "gen_ai.response.model": MODEL, "gen_ai.usage.input_tokens": 1180,
            "gen_ai.usage.output_tokens": 62}
    wrong = {k: a.get(k) for k, v in want.items() if a.get(k) != v}
    expect(not wrong,
           f"The chat span should carry {want}, but these were missing or different: {wrong}. "
           "The request's attributes come from gen_ai_attributes(); the response's model and the "
           "tokens from the reply (reply[\"model\"], reply[\"usage\"][\"prompt_tokens\"] and "
           "[\"completion_tokens\"]).", see=GENAI)
    expect(a.get("gen_ai.provider.name"),
           "The chat span has no gen_ai.provider.name: gen_ai_attributes() should add it.", see=GENAI)
    embed = memory.named(EMBED_SPAN)[0]
    expect(embed["kind"] == "CLIENT" and embed["attributes"].get("gen_ai.operation.name") == "embeddings"
           and embed["attributes"].get("gen_ai.request.model") == EMBED,
           f"The {EMBED_SPAN} span should be a CLIENT span with gen_ai.operation.name "
           f"\"embeddings\" and gen_ai.request.model {EMBED!r}; it has kind {embed['kind']} and "
           f"{embed['attributes']}.", see=GENAI)


def test_the_root_span_says_how_it_ended():
    """the ask span says whether it knew, and which chunks it cited"""
    module = observe()
    results, memory, _ = traced_run(module, [UNDO, PASTA])
    roots = memory.named("ask")
    expect(len(roots) == 2, f"Two questions should make two ask spans, not {len(roots)}.", see=SPANS)
    undo, pasta = sorted(roots, key=lambda s: s["start"])
    expect(undo["attributes"].get("assistant.no_answer") is False
           and pasta["attributes"].get("assistant.no_answer") is True,
           "The ask span should carry assistant.no_answer: False when the model answered, True for "
           f"\"I don't know\". Undo's had {undo['attributes'].get('assistant.no_answer')!r}, pasta's "
           f"{pasta['attributes'].get('assistant.no_answer')!r}.", see=TASK2)
    expect(list(undo["attributes"].get("assistant.citations") or []) == ["git-undo#8", "git-undo#9"],
           "The ask span should carry assistant.citations, the cited chunk ids, like "
           f"['git-undo#8', 'git-undo#9']; it had {undo['attributes'].get('assistant.citations')!r}.",
           see=TASK2)
    pasta_steps = [s["name"] for s in memory.children(pasta)]
    expect(CHAT_SPAN not in pasta_steps,
           f"\"{PASTA}\" scores under min_score, so it never reaches the model: its trace should "
           f"have no chat span, but has {pasta_steps}.", see=TASK2)


def test_the_question_is_in_the_trace_only_when_asked_for():
    """the question goes in the trace only when content capture is on"""
    module = observe()
    _, memory, _ = traced_run(module, [UNDO], capture=False)
    leaks = [s["name"] for s in memory.spans
             if any(UNDO in str(v) for v in s["attributes"].values())]
    expect(not leaks,
           f"With OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT unset, the question is in the "
           f"span(s) {leaks}. Questions can hold personal data: add it only "
           "`if capture_content():`.", see=PRIVACY)
    _, memory, _ = traced_run(module, [UNDO], capture=True)
    root = memory.named("ask")[0]
    expect(root["attributes"].get("assistant.question") == UNDO,
           "With OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=SPAN_ONLY, the ask span should "
           "carry the question as assistant.question.", see=PRIVACY)
    every = " ".join(str(v) for s in memory.spans for v in s["attributes"].values())
    expect(module.assistant.SYSTEM[:50] not in every,
           "A span holds the system prompt: keep the prompt out of spans.", see=PRIVACY)


def test_a_failed_call_is_recorded_on_its_span():
    """a failed model call leaves ERROR spans with the exception and error.type"""
    module = observe()
    error, memory = ask_error(module, 503)
    if not isinstance(error, module.assistant.AssistantError):
        fail(f"When the model API answers 503, ask() should raise the AssistantError again after "
             f"logging it, but it gave back {short(error)}.", see=ERRORS)
    chat = memory.named(CHAT_SPAN)
    expect(chat, f"When the model call fails there should still be a {CHAT_SPAN!r} span.", see=ERRORS)
    chat = chat[0]
    expect(chat["status"] == "ERROR" and "exception" in chat["events"],
           f"The failed chat span should have status ERROR and an \"exception\" event. It has "
           f"status {chat['status']} and events {chat['events']}. start_as_current_span() records "
           "both when the error leaves its `with` block: raise it again, don't swallow it.",
           see=ERRORS)
    expect(chat["attributes"].get("error.type") == "503",
           f"The failed chat span should carry error.type \"503\" (the status, as text); it has "
           f"{chat['attributes'].get('error.type')!r}. In call_model(), catch "
           "assistant.AssistantError, span.set_attribute(\"error.type\", str(err.status)), then "
           "raise.", see=ERRORS)
    root = memory.named("ask")
    expect(root and root[0]["status"] == "ERROR",
           "The ask span should end with status ERROR too: the error passes through it.", see=ERRORS)
