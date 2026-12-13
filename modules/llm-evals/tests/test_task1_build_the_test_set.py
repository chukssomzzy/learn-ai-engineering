"""Build the test set"""

import json

from _checks import (ANSWERING, ENV, EXPECTED_LESSON, LABELLING, LABELS, OUT_OF_SCOPE, TASK1,
                     TEST_SET, TO_LABEL, chunks_of_corpus, read_test_set, run, solution)

from course.embeddings import load_corpus
from course.testing import expect, expect_env_not_tracked, fail, module_dir

STARTER = [json.loads(line) for line in
           (module_dir() / "starter" / "test_set.jsonl").read_text(encoding="utf-8").splitlines()]


def test_no_env_file_is_tracked():
    """Git doesn't track a .env file"""
    expect_env_not_tracked(see=ENV)


def test_the_course_cases_are_all_there():
    """test_set.jsonl still has the course's 30 questions, and their labels"""
    cases = {case["id"]: case for case in read_test_set()}
    for given in STARTER:
        case = cases.get(given["id"])
        if case is None:
            fail(f"test_set.jsonl has no case with the id {given['id']!r} any more. Keep the 30 "
                 "cases the starter has (you may add your own after them).", see=TEST_SET)
        expect(case["question"] == given["question"],
               f"{given['id']}'s question changed: it should still be {given['question']!r}. A test "
               "set records what people really asked, so don't tidy the questions up.", see=TEST_SET)
        if given["id"] not in TO_LABEL:
            for field in ("lesson", "phrase", "must_say"):
                expect(case[field] == given[field],
                       f"{given['id']}'s {field} changed from {given[field]!r} to {case[field]!r}. "
                       f"Label only the four cases that have \"?\" ({', '.join(TO_LABEL)}), and "
                       "leave the course's labels as they are.", see=TASK1)


def test_the_four_cases_are_labelled():
    """you labelled q27 to q30: a lesson, a phrase and a key phrase, or null for all three"""
    cases = {case["id"]: case for case in read_test_set()}
    slugs = [lesson["slug"] for lesson in load_corpus()]
    chunks = chunks_of_corpus()
    for case_id in TO_LABEL:
        case = cases[case_id]
        labels = (case["lesson"], case["phrase"], case["must_say"])
        if "?" in labels:
            fail(f"{case_id} ({case['question']!r}) still has \"?\" as a label. Task 1 asks you "
                 "to label it: the lesson that answers it, a phrase copied from the chunk that "
                 "answers it, and a key phrase a right answer must say. Or null for all three if "
                 "no lesson answers it.", see=LABELLING)
        if any(label in ("null", "None", "none", "") for label in labels):
            fail(f"{case_id} has {labels} as its labels. To say \"no lesson answers this\", write "
                 "JSON's null with no quotes: \"lesson\": null, \"phrase\": null, \"must_say\": null.",
                 see=OUT_OF_SCOPE)
        expected = EXPECTED_LESSON[case_id]
        if expected is None:
            expect(labels == (None, None, None),
                   f"{case_id} asks {case['question']!r}, and none of the eight lessons answers "
                   f"that, but its labels are {labels}. A question the bot shouldn't answer gets "
                   "null for all three: \"lesson\": null, \"phrase\": null, \"must_say\": null.",
                   see=OUT_OF_SCOPE)
            continue
        if None in labels:
            fail(f"{case_id} asks {case['question']!r}, and one of the lessons does answer it, but "
                 f"its labels are {labels}. Give it all three: the lesson, a phrase and a key "
                 "phrase. (null for all three is only for questions no lesson answers.)",
                 see=LABELLING)
        if case["lesson"] not in slugs:
            fail(f"{case_id}'s lesson is {case['lesson']!r}, which isn't one of the eight lessons. "
                 f"The lesson is a slug, the part before # in a chunk id: {', '.join(slugs)}.",
                 see=LABELLING)
        expect(case["lesson"] == expected,
               f"{case_id} asks {case['question']!r}, but its lesson is {case['lesson']!r}. Search "
               "for the question (see Labelling a question) and read the chunks that come back: "
               "which lesson's chunk really answers it?", see=LABELLING)
        phrase = case["phrase"]
        expect(isinstance(phrase, str) and len(phrase.split()) >= 3,
               f"{case_id}'s phrase is {phrase!r}. Use a phrase of 3 to 10 words: a word or two "
               "appears in too many chunks to point at the one that answers.", see=LABELS)
        expect("\n" not in phrase,
               f"{case_id}'s phrase runs over two lines. Copy it from inside one line of the "
               "chunk, so it still matches when the lesson is cut into chunks another way.",
               see=LABELS)
        found = [chunk["id"] for chunk in chunks
                 if chunk["lesson"] == case["lesson"] and phrase in chunk["text"]]
        if not found:
            fail(f"{case_id}'s phrase {phrase!r} isn't in any chunk of {case['lesson']}, word for "
                 "word. Copy it exactly, with the same capitals, punctuation and backticks: "
                 "print the chunk with print(chunk[\"text\"]) and copy from there.", see=LABELLING)
        wrong = [chunk_id for chunk_id in found if chunk_id not in ANSWERING[case_id]]
        if wrong:
            fail(f"{case_id}'s phrase {phrase!r} is in {', '.join(found)}, and {', '.join(wrong)} "
                 f"doesn't answer {case['question']!r}. Pick a phrase from the sentence that "
                 "answers the question, one that only that chunk has.", see=LABELS)
        must_say = case["must_say"]
        texts = [chunk["text"].lower() for chunk in chunks if chunk["id"] in found]
        expect(isinstance(must_say, str) and len(must_say.strip()) >= 4,
               f"{case_id}'s must_say is {must_say!r}. It's the words a right answer must contain: "
               "a command, a name or a short phrase of at least 4 characters, like \"git stash\".",
               see=LABELLING)
        expect(any(must_say.lower() in text for text in texts),
               f"{case_id}'s must_say {must_say!r} isn't in the chunk that answers it ({found[0]}). "
               "Take it from that chunk: the command or term the answer hinges on.", see=LABELLING)


def test_load_test_set_reads_every_case():
    """load_test_set() gives back every case in the file, in order"""
    s = solution()
    got = run(s, "load_test_set", task="Task 1", see=TASK1)
    cases = read_test_set()
    expect(isinstance(got, list),
           f"load_test_set() should give back a list of dictionaries, but gave back {type(got).__name__}. "
           "Make a list with one json.loads(line) for each line.", see=TEST_SET)
    expect(len(got) == len(cases),
           f"load_test_set() gave back {len(got)} cases, but test_set.jsonl has {len(cases)}. "
           "Is there a `return` inside the loop, or do you leave out more than blank lines?", see=TEST_SET)
    expect(got == cases,
           f"load_test_set()'s first case is {got[0]!r:.150}, but the file's first line is "
           f"{cases[0]!r:.150}. Turn each line into a dictionary with json.loads(line), and keep "
           "the file's order.", see=TEST_SET)


def test_load_test_set_uses_its_path(tmp_path):
    """load_test_set(path) reads the file it's given, and leaves out blank lines"""
    s = solution()
    path = tmp_path / "mini.jsonl"
    rows = [{"id": "x1", "question": "Q?", "lesson": None, "phrase": None, "must_say": None},
            {"id": "x2", "question": "R?", "lesson": "git-undo", "phrase": "a b c", "must_say": "git"}]
    path.write_text(json.dumps(rows[0]) + "\n\n" + json.dumps(rows[1]) + "\n", encoding="utf-8")
    got = run(s, "load_test_set", path, task="Task 1", see=TASK1)
    expect(got == rows,
           f"load_test_set(path) on a two-line file gave back {got!r:.200}. Open `path`, the "
           "parameter, not TEST_SET, and leave out blank lines (`if line.strip()`).", see=TEST_SET)


def test_is_relevant():
    """is_relevant() checks the lesson and the phrase"""
    s = solution()
    case = {"id": "q28", "question": "How do I undo a commit I already pushed?",
            "lesson": "git-undo", "phrase": "adds a new commit that reverses it", "must_say": "git revert"}
    chunk = {"id": "git-undo#8", "lesson": "git-undo", "title": "Undo", "track": "Git essentials",
             "text": "| Undo a pushed commit | `git revert <hash>` (adds a new commit that reverses it) |"}
    other_lesson = dict(chunk, id="git-commits#3", lesson="git-commits")
    other_text = dict(chunk, id="git-undo#9", text="Rule of thumb: never rewrite history.")
    got = run(s, "is_relevant", chunk, case, task="Task 1", see=TASK1)
    expect(got is True,
           f"is_relevant(chunk, case) should be True for a chunk of the case's lesson whose text "
           f"contains its phrase, but it's {got!r}. Use `case[\"phrase\"] in chunk[\"text\"]`.",
           see=LABELS)
    got = run(s, "is_relevant", other_text, case, task="Task 1", see=TASK1)
    expect(got is False,
           f"is_relevant() is {got!r} for a chunk that doesn't contain the phrase. It should be "
           "False: the phrase must be IN the chunk's text.", see=LABELS)
    got = run(s, "is_relevant", other_lesson, case, task="Task 1", see=TASK1)
    expect(got is False,
           f"is_relevant() is {got!r} for a chunk of another lesson (git-commits) that happens to "
           "contain the phrase. Check the lesson too: chunk[\"lesson\"] == case[\"lesson\"].",
           see=LABELS)
    none_case = {"id": "q29", "question": "How do I write a SQL JOIN?", "lesson": None,
                 "phrase": None, "must_say": None}
    try:
        got = s.is_relevant(chunk, none_case)
    except TypeError as err:
        fail(f"is_relevant(chunk, case) crashed with TypeError: {err}, for a case with no lesson "
             "(its phrase is None). Compare the lessons FIRST, then `and`, then the phrase: when "
             "the lessons differ, Python stops there and never looks for None in the text.",
             see=OUT_OF_SCOPE)
    expect(got is False,
           f"is_relevant() is {got!r} for a case with no lesson. No chunk answers it, so it's "
           "False. Compare the lessons FIRST, with `and` after: then Python never looks for a "
           "None phrase in the text.", see=OUT_OF_SCOPE)
