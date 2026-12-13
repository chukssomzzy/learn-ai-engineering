"""Use prompt caching"""

from _checks import (
    ADA_FACTS, FRIENDLY, READ_CACHED, STAMP_FIRST, STAMPS, TASK2, TASK4, call_pure, expect_answers,
    expect_chat_requests_well_formed, only_stamps_differ, run_chat, show, solution, system_text,
)

from course.testing import fail

TEXTS = ["Hi! I'm Ada. I'm learning Python in the evenings after work, about an hour a day.",
         "My goal is a small app that tracks my running times. Where should I start?",
         "What should I study next, then?"]


def stamps_in(text):
    return [s for s in STAMPS if s in str(text)]


def test_stable_part_first():
    """build_messages() puts Sam's instructions first, then the memory, then the summary"""
    module = solution()
    session = module.new_session(["Ada likes tea."])
    session["summary"] = "Ada asked about dictionaries."
    session["history"] = [{"role": "user", "content": "What's next?"}]
    got = call_pure(module, "build_messages", session, shown="session")
    text = system_text({"messages": got}) if isinstance(got, list) else ""
    parts = [module.SYSTEM, module.MEMORY_HEADING, "Ada likes tea.", module.SUMMARY_HEADING,
             "Ada asked about dictionaries."]
    missing = [p for p in parts if p not in text]
    if missing:
        fail(f"build_messages(session)'s system message is {text!r:.300}: it doesn't have "
             f"{missing[0]!r:.80}. It holds SYSTEM, the memory and the summary.", see=FRIENDLY)
    if not text.startswith(module.SYSTEM):
        fail("build_messages(session)'s system message should start with SYSTEM: it never "
             "changes, so it goes first.", see=FRIENDLY)
    if text.index(module.MEMORY_HEADING) > text.index(module.SUMMARY_HEADING):
        fail("build_messages(session) puts the summary before the memory. The memory stays the "
             "same for a whole session, but the summary changes every time you compact, and a "
             "cache only reuses the start of a request up to the first change. Put the memory "
             "first: SYSTEM, then the memory, then the summary.", see=FRIENDLY)


def test_the_time_goes_at_the_end():
    """the time goes in the newest user message, and each request starts like the one before"""
    module = solution()
    run = run_chat(module, TEXTS, 2000)
    expect_answers(module, run, [None] * len(TEXTS), TASK4)
    expect_chat_requests_well_formed(run, 2000, TEXTS)
    chats = [run.bodies[i].get("messages") or [] for i in run.chats()]
    for n, messages in enumerate(chats):
        if stamps_in(system_text({"messages": messages})):
            fail(f"{run.what}: the system message holds the time "
                 f"({stamps_in(system_text({'messages': messages}))[0]}). It changes on every "
                 "request, so no request starts like the one before, and nothing can be cached. "
                 "Put the time in the user's message instead: "
                 "{\"role\": \"user\", \"content\": f\"[{now()}] {text}\"}.", see=FRIENDLY)
        if not stamps_in(messages[-1].get("content")):
            fail(f"{run.what}: the newest message, {show(messages[-1:], 60)}, doesn't hold the "
                 "time. Call now() and put the time at the front of the user's message: "
                 "{\"role\": \"user\", \"content\": f\"[{now()}] {text}\"}.", see=TASK4)
    for n in range(1, len(chats)):
        before, after = chats[n - 1], chats[n]
        if after[:len(before)] != before:
            i = next((i for i, (a, b) in enumerate(zip(before, after)) if a != b), len(after))
            if only_stamps_differ(before, after[:len(before)]):
                fail(f"{run.what}: request {n + 1} doesn't start like request {n}: message {i + 1} "
                     f"was {show(before[i:i + 1], 60)} and became {show(after[i:i + 1], 60)}, "
                     f"without its time. {STAMP_FIRST}", see=TASK4)
            fail(f"{run.what}: request {n + 1} doesn't start like request {n}: message {i + 1} "
                 f"was {show(before[i:i + 1], 60)} and became {show(after[i:i + 1], 60)}. Only "
                 "add to the end of a conversation: a cache can only reuse the start of a request "
                 "that is exactly the same as before.", see=FRIENDLY)


def test_cached_tokens():
    """cached_tokens() reads the cached tokens from a reply's usage, or None if it isn't there"""
    module = solution()
    cases = [
        ({"prompt_tokens": 300, "prompt_tokens_details": {"cached_tokens": 256}}, 256),
        ({"prompt_tokens": 300, "prompt_tokens_details": {"cached_tokens": 0}}, 0),
        ({"prompt_tokens": 300}, None),
        ({"prompt_tokens": 300, "prompt_tokens_details": None}, None),
        ({}, None),
    ]
    for usage, want in cases:
        got = call_pure(module, "cached_tokens", usage, shown=repr(usage))
        if got != want or type(got) is not type(want):
            hint = ""
            if want is None and got == 0:
                hint = (" A provider that doesn't report cached tokens isn't saying 0: give back "
                        "None, so your program can say \"not reported\".")
            elif want == 0 and got is None:
                hint = " 0 is a real answer here: the provider said nothing was cached."
            fail(f"cached_tokens({usage!r}) gave back {got!r}, but it should give back {want!r}."
                 f"{hint} The number is in usage[\"prompt_tokens_details\"][\"cached_tokens\"], and "
                 "prompt_tokens_details may be missing, or None: (usage.get(...) or {}).get(...).",
                 see=READ_CACHED)


def test_send_keeps_the_usage_and_the_second_request_is_cached():
    """send() keeps each reply's usage, and the fake model caches the second request"""
    module = solution()
    run = run_chat(module, TEXTS[:2], 2000)
    expect_answers(module, run, [None, None], TASK4)
    usage = run.session.get("usage")
    if not isinstance(usage, list) or len(usage) != 2:
        fail(f"After two calls of send(), session[\"usage\"] is {usage!r:.200}. Keep each reply's "
             "usage: session[\"usage\"].append(response.get(\"usage\") or {}).", see=READ_CACHED)
    if not all(isinstance(u, dict) and "prompt_tokens" in u for u in usage):
        fail(f"session[\"usage\"] holds {usage!r:.200}. Keep each reply's whole usage dictionary: "
             "response[\"usage\"].", see=READ_CACHED)
    cached = (usage[1].get("prompt_tokens_details") or {}).get("cached_tokens")
    if not cached:
        sent = [run.bodies[i].get("messages") or [] for i in run.chats()]
        if len(sent) >= 2 and only_stamps_differ(sent[0], sent[1][:len(sent[0])]):
            fail("The fake model cached nothing of the second request: a message of the first "
                 f"lost its time. {STAMP_FIRST}", see=TASK4)
        fail(f"The fake model cached nothing of the second request (usage {usage[1]!r:.200}). It "
             "caches the start a request shares with an earlier one: the second request should "
             "start with every message of the first.", see=FRIENDLY)


def test_the_cache_survives_a_summary():
    """after a summary, the start of the request (Sam's instructions and memory) is still cached"""
    module = solution()
    session = module.new_session(ADA_FACTS)
    texts = list(module.DEMO_FIRST)
    run = run_chat(module, texts, 300, session=session)
    expect_answers(module, run, [None] * len(texts), TASK4)
    if not run.summaries():
        stamped = [m for m in run.session.get("history") or []
                   if isinstance(m, dict) and m.get("role") == "user" and stamps_in(m.get("content"))]
        if not stamped:
            fail(f"{run.what}: nothing was summarised, because the user's messages hold no time. "
                 "With the time in each one, this conversation goes over the budget of 300 tokens. "
                 + STAMP_FIRST, see=TASK4)
        fail(f"{run.what}: the conversation went over the budget of 300 tokens, but nothing was "
             "summarised. Check Task 2's step 3 in send(): when count(messages) > budget, "
             "summarise what trim(messages, budget // 2) dropped.", see=TASK2)
    turn = sum(1 for c in run.chats() if c < run.summaries()[0])
    usage = run.session["usage"][turn] if len(run.session["usage"]) > turn else {}
    cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
    if not cached:
        fail("After the summary, the fake model cached nothing of the next request: its start "
             "changed. Keep SYSTEM and the memory first, and the summary after them, so only the "
             "part from the summary on is new.", see=FRIENDLY)
