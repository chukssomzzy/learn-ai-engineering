"""Decide RAG or fine-tune for three cases"""

from _checks import CHOICES, CHOOSING, FINE_TUNING, PROMPTING, RAG, TASK1, run, short, solution

from course.testing import expect, fail

WANT = {"c1": "rag", "c2": "fine-tune", "c3": "prompting"}

WRONG = {
    ("c1", "fine-tune"): "c1 asks a 135M model to know facts by heart, and the facts change every "
                         "week. In the course's own test, SmolLM2-135M fine-tuned to answer "
                         "learned the answers' format and made the facts up. Facts that change "
                         "belong in retrieval: the model reads this week's lesson text, and can "
                         "cite it.",
    ("c1", "prompting"): "c1 needs the facts in the lessons, and a prompt can't hold 400 answers "
                         "that change every week. Give the model the right lesson text when it "
                         "answers: that's retrieval.",
    ("c2", "rag"): "c2 isn't about facts: every question gets the same kind of answer, one "
                   "label in a fixed JSON format. Retrieval adds text to read, not a skill. A "
                   "narrow task, a small cheap model, thousands of calls a day and 348 labelled "
                   "examples: that's what fine-tuning is for.",
    ("c2", "prompting"): "c2 has been tried with a prompt: three examples get about 1 question in "
                         "4 right. A narrow task with a fixed format, a small model, thousands of "
                         "calls a day and 348 labelled examples is the case for fine-tuning.",
    ("c3", "fine-tune"): "c3's problem is length and style, and nobody has tried saying so in the "
                         "system prompt yet. Always try a clear instruction first: it costs a "
                         "minute, and training costs data, time and a model to maintain.",
    ("c3", "rag"): "c3 is about how the answers are written, not what facts they hold, so "
                   "retrieving more text won't help. Try an instruction in the system prompt "
                   "first.",
}
SEE = {"c1": RAG, "c2": FINE_TUNING, "c3": PROMPTING}

# Words a reason for each case is likely to use. Any one will do.
IDEAS = {
    "c1": ("fact", "change", "edit", "update", "week", "cite", "citation", "source", "made up",
           "make up", "makes up", "making up", "invent", "hallucinat", "retriev", "look up",
           "search", "lesson text", "current"),
    "c2": ("format", "json", "narrow", "one task", "single task", "cheap", "cost", "fast",
           "latency", "speed", "small", "label", "example", "thousand", "1 in 4", "25",
           "classif", "rout", "data"),
    "c3": ("prompt", "instruction", "system", "first", "ask", "try", "tell", "simple", "easy",
           "cheap", "quick", "style"),
}


def chosen():
    s = solution()
    got = run(s, "decisions", task="Task 1", see=TASK1)
    if not isinstance(got, dict):
        fail(f"decisions() should give back a dictionary, like {{\"c1\": {{\"choice\": \"rag\", "
             f"\"reason\": \"...\"}}, ...}}, but gave back {short(got)}.", see=TASK1)
    missing = [case_id for case_id in WANT if case_id not in got]
    expect(not missing,
           f"decisions() has no entry for {', '.join(missing)}. Give one for each case in CASES, "
           "under its id: \"c1\", \"c2\" and \"c3\".", see=TASK1)
    for case_id in WANT:
        entry = got[case_id]
        if not (isinstance(entry, dict) and "choice" in entry and "reason" in entry):
            fail(f"decisions()[{case_id!r}] should be a dictionary with a \"choice\" and a "
                 f"\"reason\", but it's {short(entry)}.", see=TASK1)
    return got


def test_every_case_has_a_choice():
    """decisions() gives a choice from CHOICES for each of the three cases"""
    got = chosen()
    for case_id in WANT:
        choice = got[case_id]["choice"]
        expect(choice in CHOICES,
               f"The choice for {case_id} is {choice!r}, but it must be one of CHOICES, spelled "
               f"exactly: {', '.join(repr(c) for c in CHOICES)}.", see=TASK1)


def test_the_right_tool_for_each_case():
    """each case gets the right tool: RAG, fine-tuning or a better prompt"""
    got = chosen()
    for case_id, want in WANT.items():
        choice = got[case_id]["choice"]
        if choice != want:
            fail(WRONG.get((case_id, choice), f"The choice for {case_id} should be {want!r}."),
                 see=SEE[case_id])


def test_each_choice_has_a_reason():
    """each choice comes with a reason of its own"""
    got = chosen()
    reasons = {case_id: got[case_id]["reason"] for case_id in WANT}
    for case_id, reason in reasons.items():
        if not isinstance(reason, str) or len(reason.split()) < 6:
            fail(f"The reason for {case_id} is {short(reason)}. Write a sentence of your own (6 "
                 "words or more) that says why: someone reading your choice later should "
                 "understand it.", see=CHOOSING)
    expect(len(set(reasons.values())) == 3,
           "Two of your reasons are the same text. Each case has its own reason: say what in "
           "that case decides it.", see=CHOOSING)
    for case_id, reason in reasons.items():
        text = reason.lower()
        expect(any(idea in text for idea in IDEAS[case_id]),
               f"Your reason for {case_id}, {reason!r}, doesn't say what decides it. Name the "
               "deciding fact from the case, like " + {
                   "c1": "facts that change, or a small model making facts up.",
                   "c2": "a narrow task with a fixed format, a small cheap model, or the "
                         "labelled examples.",
                   "c3": "that nobody has tried a clear instruction in the prompt yet."}[case_id],
               see=SEE[case_id])
