"""Summarise old turns"""

from _checks import (
    CONVERSATION, KNOWS_NAME, SUMMARIES, SUMMARISER, SUMMARY_ADA, TASK2, call_pure,
    call_with_model, expect_answers, expect_chat_requests_well_formed, expect_history_matches,
    expect_summarised_when_over, reply_text, run_chat, show, solution, system_text, user_text,
)

from course.testing import fail

MORE = ["What should I study next, then?", "Can you give me another exercise?", "And one more?"]


def check_summary_request(module, summary, dropped):
    what = f"summarise(client, model, {summary!r}, dropped)"
    got, requests = call_with_model(module, "summarise", summary, dropped, what=what)
    if len(requests) != 1:
        fail(f"{what} sent {len(requests)} request(s) to the model. It should send one: "
             "chat(client, model, messages).", see=SUMMARIES)
    body = requests[0]["body"] or {}
    messages = body.get("messages") or []
    if SUMMARISER not in system_text(body):
        fail(f"{what} sent {show(messages)}. Start with the summariser's instructions, as a system "
             "message: {\"role\": \"system\", \"content\": SUMMARY_PROMPT}. (Not Sam's SYSTEM: "
             "this request asks for a summary, not an answer.)", see=SUMMARIES)
    asked = user_text(body)
    for m in dropped:
        if m["content"] not in asked:
            fail(f"{what}: the request's user message doesn't hold {m['content']!r}. Put every "
                 "dropped message in it, as text: transcript(dropped).", see=SUMMARIES)
    if summary and summary not in asked:
        fail(f"{what}: the request doesn't hold the summary so far, {summary!r}, so the new "
             "summary would forget it. Put it in the user message too, before the turns: "
             "f\"Summary so far: {summary}\\n\\n{text}\".", see=SUMMARIES)
    want = reply_text(requests[0]["rule"])
    if got != want:
        fail(f"{what} gave back {str(got)[:150]!r}, but the model wrote {want!r}. Give back the "
             "summary's text: response[\"choices\"][0][\"message\"][\"content\"], with .strip().",
             see=SUMMARIES)
    return got


def test_summarise_sends_the_dropped_turns():
    """summarise() asks the model to summarise the dropped turns, and gives back its summary"""
    module = solution()
    got = check_summary_request(module, "", CONVERSATION[1:5])
    if got != SUMMARY_ADA:
        fail(f"summarise(client, model, '', dropped) gave back {got!r}, but should give back "
             f"{SUMMARY_ADA!r}.", see=SUMMARIES)


def test_summarise_keeps_the_summary_so_far():
    """a new summary is written from the summary so far plus the newly dropped turns"""
    module = solution()
    check_summary_request(module, "Ada is learning Python.", CONVERSATION[5:7])


def test_build_messages_adds_the_summary():
    """build_messages() puts the summary in the system message, after SYSTEM"""
    module = solution()
    session = module.new_session()
    session["summary"] = "Ada is learning Python."
    session["history"] = [{"role": "user", "content": "What's next?"}]
    got = call_pure(module, "build_messages", session, shown="session")
    if not isinstance(got, list) or len(got) != 2 or got[1] != session["history"][0]:
        fail(f"build_messages(session) gave {show(got) if isinstance(got, list) else repr(got)[:120]}. "
             "It should give ONE system message, then the turns in session[\"history\"].",
             see=SUMMARIES)
    text = system_text({"messages": got})
    if not text.startswith(module.SYSTEM):
        fail(f"build_messages(session)'s system message starts {text[:80]!r}. Start with SYSTEM, "
             "Sam's instructions, then add the summary after it.", see=SUMMARIES)
    if session["summary"] not in text or module.SUMMARY_HEADING not in text:
        fail(f"build_messages(session)'s system message is {text!r:.300}. When there's a summary, "
             "add it after SYSTEM, under its heading: SUMMARY_HEADING, a new line, then "
             "session[\"summary\"].", see=SUMMARIES)
    session["summary"] = ""
    got = call_pure(module, "build_messages", session, shown="session")
    if module.SUMMARY_HEADING in system_text({"messages": got}):
        fail("With no summary yet (session[\"summary\"] is \"\"), build_messages(session)'s system "
             f"message shouldn't have SUMMARY_HEADING, but it was {system_text({'messages': got})!r:.200}. "
             "Add the heading and the summary only if session[\"summary\"] isn't empty.",
             see=SUMMARIES)


def test_send_summarises_what_it_drops():
    """send() summarises the turns it drops, and Sam still knows your name"""
    module = solution()
    texts = list(module.DEMO_FIRST) + MORE
    run = run_chat(module, texts, 200)
    expect_answers(module, run, [None] * len(texts), TASK2)
    expect_chat_requests_well_formed(run, 200, texts)
    expect_summarised_when_over(module, run, 200)
    expect_history_matches(run)
    if run.answers[3] != KNOWS_NAME:
        fail(f"Asked {texts[3]!r} after the first summary, the fake model answered "
             f"{run.answers[3]!r}: Ada's name wasn't in the request. The summary must be in the "
             "system message of the requests after it.", see=SUMMARIES)
    summaries = run.summaries()
    if len(summaries) > 1:
        first = reply_text(run.requests[summaries[0]]["rule"])
        if first not in user_text(run.bodies[summaries[1]]):
            fail("The second summary request didn't hold the first summary, so the new summary "
                 "forgets what the first one said. Pass session[\"summary\"] to summarise().",
                 see=SUMMARIES)
