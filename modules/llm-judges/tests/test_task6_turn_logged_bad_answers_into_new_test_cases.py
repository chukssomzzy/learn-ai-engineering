"""Turn logged bad answers into new test cases"""

from _checks import (LOGS, TASK6, by_id, fake, read_answers, run, solution, text_of)

from course.testing import FriendlyFailure, expect, fail

OPTIONAL = True

KEPT = ["log-a04", "log-a07", "log-a10", "log-a13", "log-a15", "log-a16", "log-a22", "log-a24"]


def test_grounded():
    """grounded() keeps a case only if its phrase and must_say are in a chunk of its lesson"""
    s = solution()
    case = {"id": "log-a07", "question": "How do I unstage a file I added by mistake?",
            "lesson": "git-undo", "phrase": "Unstage a file (keep the edits)",
            "must_say": "git restore --staged"}
    for changed, want, why in (
            ({}, True, "its phrase is in git-undo#8, and so is its must_say"),
            ({"phrase": "Unstage a file and keep the edits"}, False,
             "its phrase isn't in any chunk word for word: the model reworded it"),
            ({"lesson": "git-commits"}, False, "its phrase is in a git-undo chunk, not a git-commits one"),
            ({"must_say": "git stash"}, False, "the chunk with its phrase doesn't say \"git stash\""),
            ({"must_say": "GIT RESTORE --STAGED"}, True, "must_say is compared ignoring capitals"),
            ({"lesson": None, "phrase": None, "must_say": None}, True,
             "no lesson answers it, and its phrase and must_say are None too"),
            ({"lesson": None}, False, "it has no lesson, but a phrase and a must_say")):
        mine = {**case, **changed}
        try:
            got = s.grounded(mine)
        except NotImplementedError:
            fail("grounded() isn't written yet. Task 6 asks you to write it.", see=TASK6)
        except Exception as err:  # noqa: BLE001 - explained to the learner
            fail(f"grounded() crashed with {type(err).__name__}: {err}, for a case whose labels "
                 f"are {mine['lesson']!r}, {mine['phrase']!r}, {mine['must_say']!r}. Check "
                 "`case[\"lesson\"] is None` first.", see=LOGS)
        expect(got is want,
               f"grounded() gave {got!r} for a case with lesson {mine['lesson']!r}, phrase "
               f"{mine['phrase']!r} and must_say {mine['must_say']!r}, but it should be {want}: "
               f"{why}.", see=LOGS)


def test_propose_case():
    """propose_case() asks the model for labels as JSON, with CASE"""
    s = solution()
    entry = by_id(read_answers(), "a07")
    crash = None
    with fake() as llm:
        try:
            got = run(s, "propose_case", entry, task="Task 6", see=TASK6)
        except FriendlyFailure as err:  # the request may explain it better: check that first
            crash = err
        sent = llm.model_requests
    if crash is not None and not sent:
        raise crash
    expect(len(sent) == 1,
           f"propose_case() sent {len(sent)} request(s): send one, with "
           "bot.chat(messages, response_format=CASE).", see=LOGS)
    body = sent[0]["body"] or {}
    expect(body.get("response_format") == s.CASE,
           "propose_case() didn't send CASE as the response_format. Call "
           "bot.chat(messages, response_format=CASE).", see=LOGS)
    messages = body.get("messages") or [{}]
    expect(entry["question"] in str(messages[-1].get("content")),
           "propose_case() didn't put the question in its (last) user message.", see=LOGS)
    expect(all(chunk_id in text_of(sent[0]) for chunk_id in entry["chunks"]),
           "propose_case() didn't send the chunks the bot was given (their ids and texts): the "
           "model can only copy a phrase from text it's shown.", see=LOGS)
    if crash is not None:
        raise crash
    expect(got == {"lesson": "git-undo", "phrase": "Unstage a file (keep the edits)",
                   "must_say": "git restore --staged"},
           f"propose_case() gave back {got!r:.200}: give back json.loads(reply), the dictionary "
           "the model sent.", see=LOGS)


def test_new_cases():
    """new_cases() makes a grounded test case from each new question labelled bad"""
    s = solution()
    entries = read_answers()
    known = {case["question"] for case in s.DEV}
    crash = None
    with fake() as llm:
        try:
            got = run(s, "new_cases", entries, known, task="Task 6", see=TASK6)
        except FriendlyFailure as err:  # the requests may explain it better: check them first
            crash = err
        sent = llm.model_requests
    asked = [e["id"] for e in entries if any(e["question"] in text_of(r) for r in sent)]
    expect("a27" not in asked,
           "new_cases() asked the model about a27, whose question the dev set already has "
           "(it's in known). Skip those: ask about the other 9 only.", see=LOGS)
    if crash is not None:
        raise crash
    expect(isinstance(got, list) and all(isinstance(case, dict) for case in got),
           f"new_cases() should give back a list of test cases, but gave back {got!r:.150}.",
           see=LOGS)
    expect(len(sent) == 9,
           f"new_cases() asked the model {len(sent)} time(s). Of the 30 answers, 10 are labelled "
           "bad, and one of those (a27) asks a question the dev set already has: ask about the "
           "other 9 only.", see=LOGS)
    ids = [case.get("id") for case in got]
    if "log-a19" in ids:
        fail("new_cases() kept log-a19, but the model's phrase for it, \"removes it from the stash "
             "list\", isn't in any chunk: the model made it up. Keep a case only if grounded(case).",
             see=LOGS)
    expect(ids == KEPT,
           f"new_cases() kept {ids}, but it should keep {KEPT}: each bad answer's question that "
           "isn't known yet, when its proposed case is grounded, in the order of the file. Each "
           "id is \"log-\" + the entry's id.", see=LOGS)
    a07 = got[ids.index("log-a07")]
    want = {"id": "log-a07", "question": "How do I unstage a file I added by mistake?",
            "lesson": "git-undo", "phrase": "Unstage a file (keep the edits)",
            "must_say": "git restore --staged"}
    expect(a07 == want,
           f"new_cases()'s case for a07 is {a07!r:.250}, but a test case in the \"Evals 1\" format "
           f"is {want!r}.", see=LOGS)
