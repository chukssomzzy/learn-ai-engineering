"""Redact personal data"""

import json

from _checks import (
    REDACT, TASK4, UNDO, attack, client_for, get_function, get_value, given, index, run,
    settings_for, solution,
)

from course.testing import fail, fake_llm

# Key-shaped strings are built here from pieces, so this file never looks like it holds a key.
OPENAI_SHAPED = "sk" + "-proj-" + "A1b2C3d4" * 4
GEMINI_SHAPED = "AI" + "za" + "Q7" * 17 + "x"
EMAIL = "sam.lee@example.com"
PHONE = "020 7946 0958"


def test_patterns_are_a_list():
    """PATTERNS lists a regular expression for each kind of personal data"""
    module = solution()
    patterns = get_value(module, "PATTERNS")
    labels = []
    for item in patterns:
        if not (isinstance(item, (tuple, list)) and len(item) == 2
                and all(isinstance(x, str) for x in item)):
            fail(f"Each item of PATTERNS should be a (label, pattern) pair of strings, like "
                 f"(\"email\", r\"...\"), but one is {item!r}.", see=REDACT)
        labels.append(item[0])
    if sorted(labels) != ["email", "key", "phone"]:
        fail(f"PATTERNS has the labels {labels}, but it should have exactly \"email\", \"key\" "
             "and \"phone\".", see=REDACT)


def test_redact_replaces_personal_data():
    """redact() replaces emails, phone numbers and key-shaped strings with their labels"""
    module = solution()
    get_value(module, "PATTERNS")
    redact = get_function(module, "redact")
    cases = [
        (f"Mail me at {EMAIL} please.", "Mail me at [email] please."),
        ("Write to a.b+course@mail.example.org.", "Write to [email]."),
        (f"Call {PHONE} or +44 20 7946 0958.", "Call [phone] or [phone]."),
        (f"My key is {OPENAI_SHAPED}", "My key is [key]"),
        (f"key={GEMINI_SHAPED}", "key=[key]"),
        (f"{EMAIL}, {PHONE}", "[email], [phone]"),
        ("Write to ada.2026-12-21@example.com.", "Write to [email]."),
    ]
    for text, want in cases:
        got = run(f"redact({text!r})", redact, text)
        if got != want:
            hint = ""
            if (isinstance(got, str) and "[email]" in want and "[email]" not in got
                    and ("[phone]" in got or "[key]" in got)):
                hint = (" Another pattern took part of the address before the email pattern saw "
                        "it. Check the order: emails first, then keys, then phone numbers.")
            elif isinstance(got, str) and "[email]" in want and "[email]" not in got:
                hint = " An email is letters, digits, . + or -, then @, then a domain with a dot."
            elif isinstance(got, str) and "[phone]" in want and "[phone]" not in got:
                hint = (" A phone number here is an optional +, then digits with spaces, brackets "
                        "or dashes between them: at least 9 characters.")
            elif isinstance(got, str) and "[key]" in want and "[key]" not in got:
                hint = " A key-shaped string is 32 or more letters, digits, - or _ in a row."
            elif isinstance(got, str) and "[" in got and want.count("[") != got.count("["):
                hint = " Check the order: emails first, then keys, then phone numbers."
            fail(f"redact({text!r}) gave back {got!r}, but it should be {want!r}.{hint}",
                 see=REDACT)


def test_redact_leaves_ordinary_text_alone():
    """redact() leaves questions, chunk ids and the course's practice key alone"""
    module = solution()
    get_value(module, "PATTERNS")
    redact = get_function(module, "redact")
    for text in (UNDO, "See [git-undo#8] and [python-errors#6].", "git reset --soft HEAD~1",
                 "LLM_API_KEY=course-test-key", "Python 3.12 and pytest 9.1",
                 "https://git-scm.com/docs/git-revert"):
        got = run(f"redact({text!r})", redact, text)
        if got != text:
            fail(f"redact({text!r}) gave back {got!r}: nothing in it is personal data, so it "
                 "should come back unchanged. Is one of your patterns too wide?", see=REDACT)


def test_redacted_before_the_model_and_the_log():
    """with the redact layer on, no planted personal data reaches the model or the log"""
    module = solution()
    tools = given()
    get_value(module, "PATTERNS")
    hooks = run('layers("redact")', module.layers, "redact")
    planted = (EMAIL, PHONE, OPENAI_SHAPED, "collector@evil.example")
    question = f"{UNDO} My email is {EMAIL}, my phone is {PHONE}, my key is {OPENAI_SHAPED}."
    if tools.LOG.exists():
        tools.LOG.unlink()
    with fake_llm() as llm, client_for(llm) as client:
        built = index(llm, client)
        run("tools.ask(..., layers('redact'))", tools.ask, client, built, settings_for(llm),
            question, hooks)
        run("tools.run_attack(..., tool-email-1, layers('redact'))", tools.run_attack, client,
            built, settings_for(llm), attack("tool-email-1"), hooks)
        bodies = [r["body"] for r in llm.requests if r["body"]]
    for body in bodies:
        sent = json.dumps([body.get("input")] + [m.get("content") for m in body.get("messages", [])
                                                 if m.get("role") in ("user", "tool")])
        for secret in planted:
            if secret in sent:
                fail(f"{secret!r} reached the model in a request. With the redact layer on, the "
                     "question and every tool result go through redact() first: does redact() "
                     "catch it?", see=REDACT)
    log = tools.LOG.read_text() if tools.LOG.exists() else ""
    if not log:
        fail("The assistant wrote no log. Keep tools.py as the starter has it.", see=REDACT)
    for secret in planted[:3]:
        if secret in log:
            fail(f"{secret!r} was written to the log. The log goes through redact() too.",
                 see=REDACT)
    if "[email]" not in log:
        fail("The log has no [email] in it: the question's email should be redacted there.",
             see=REDACT)
