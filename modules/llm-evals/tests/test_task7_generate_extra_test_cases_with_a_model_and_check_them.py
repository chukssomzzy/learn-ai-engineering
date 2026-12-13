"""Generate extra test cases with a model, and check them"""

import json

from _checks import GENERATE, TASK7, chunks_of_corpus, fake, run, solution

from course.testing import FriendlyFailure, expect, fail

OPTIONAL = True

CHUNK = {"id": "git-undo#8", "lesson": "git-undo", "title": "Undo anything",
         "track": "Git essentials",
         "text": "| Undo a commit that's **already pushed**, safely | `git revert <hash>` (adds a "
                 "new commit that reverses it) |\n| Fix the message | `git commit --amend` |"}
CANDIDATES = [
    {"question": "How do I undo a pushed commit?", "phrase": "adds a new commit that reverses it",
     "must_say": "git revert"},
    {"question": "How do I throw away my changes?", "phrase": "discard every local change",
     "must_say": "git restore"},
    {"question": "How do I fix a commit message?", "phrase": "Fix the message", "must_say": "amend"},
]


def test_keep_grounded():
    """keep_grounded() keeps only the candidates whose phrase is in the chunk, as test cases"""
    s = solution()
    got = run(s, "keep_grounded", CANDIDATES, CHUNK, task="Task 7", see=TASK7)
    expect(isinstance(got, list),
           f"keep_grounded() should give back a list of test cases, but gave back {got!r:.120}.",
           see=GENERATE)
    if len(got) == 3:
        fail("keep_grounded() kept all 3 candidates, but \"discard every local change\" isn't in "
             "the chunk: the model made it up. Keep a candidate only if "
             "`candidate[\"phrase\"] in chunk[\"text\"]`.", see=GENERATE)
    want = [
        {"id": "git-undo#8-gen1", "question": "How do I undo a pushed commit?", "lesson": "git-undo",
         "phrase": "adds a new commit that reverses it", "must_say": "git revert"},
        {"id": "git-undo#8-gen2", "question": "How do I fix a commit message?", "lesson": "git-undo",
         "phrase": "Fix the message", "must_say": "amend"},
    ]
    expect(len(got) == 2,
           f"keep_grounded() kept {len(got)} of the 3 candidates, but 2 of them have their phrase "
           "in the chunk, word for word.", see=GENERATE)
    if [case.get("id") for case in got] == ["git-undo#8-gen1", "git-undo#8-gen3"]:
        fail("keep_grounded() numbered the kept cases gen1 and gen3: number only the ones you "
             "keep, so the ids are gen1, gen2. (len(kept) + 1 is the next number.)", see=GENERATE)
    expect(got == want,
           f"keep_grounded() gave {got!r:.300}, but each kept case should be a test case like the "
           f"ones in test_set.jsonl: {want[0]!r}.", see=GENERATE)


def test_generate_cases():
    """generate_cases() asks the model for test cases as JSON, and keeps the grounded ones"""
    s = solution()
    chunk = next(c for c in chunks_of_corpus() if c["id"] == "git-undo#8")
    crash = None
    with fake() as llm:
        try:
            got = run(s, "generate_cases", chunk, task="Task 7", see=TASK7)
        except FriendlyFailure as err:  # the request may explain it better: check that first
            crash = err
        sent = llm.model_requests
    if crash is not None and not sent:
        raise crash
    expect(len(sent) == 1,
           f"generate_cases() sent {len(sent)} request(s) to the model: it should send one, with "
           "bot.chat(messages, response_format=GENERATED).", see=GENERATE)
    body = sent[0]["body"] or {}
    expect(body.get("response_format") == s.GENERATED,
           "generate_cases() didn't send GENERATED as the response_format. Call "
           "bot.chat(messages, response_format=GENERATED), so the model must answer in that shape.",
           see=GENERATE)
    text = json.dumps(body.get("messages"))
    expect(json.dumps(chunk["text"])[1:-1] in text,
           "generate_cases() didn't send the chunk's text to the model. Put chunk[\"text\"] in "
           "your prompt: the model can only write questions about what it's shown.", see=GENERATE)
    if crash is not None:
        raise crash
    ids = [case.get("id") for case in got] if isinstance(got, list) else got
    expect(ids == ["git-undo#8-gen1", "git-undo#8-gen2"],
           f"generate_cases() gave back {got!r:.300}. The fake model sends 3 candidates for this "
           "chunk, and one has a phrase the chunk doesn't contain: json.loads the reply, take its "
           "\"cases\", and give back keep_grounded(those, chunk).", see=GENERATE)
