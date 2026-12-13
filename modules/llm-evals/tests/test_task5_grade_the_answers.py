"""Grade the answers"""

from _checks import (ANSWERS, METRICS, OUT_OF_SCOPE, STRINGS, TASK5, fake, read_test_set,
                     ref_grade, ref_replies, ref_split, run, solution)

from course.testing import expect, fail

CASE = {"id": "q28", "question": "How do I undo a commit I already pushed?", "lesson": "git-undo",
        "phrase": "adds a new commit that reverses it", "must_say": "git revert"}
NO_LESSON = {"id": "q29", "question": "How do I write a SQL JOIN?", "lesson": None, "phrase": None,
             "must_say": None}
RETRIEVED = [{"id": "git-undo#8", "lesson": "git-undo", "title": "T", "track": "Git essentials",
              "text": "..."},
             {"id": "git-commits#11", "lesson": "git-commits", "title": "T", "track": "Git essentials",
              "text": "..."}]


def reply(answer, sources):
    return {"question": CASE["question"], "answer": answer, "sources": sources, "chunks": RETRIEVED}


def test_says_dont_know():
    """says_dont_know() spots "I don't know", whatever the capitals and apostrophe"""
    s = solution()
    for answer, want in (("I don't know.", True), ("i don't know", True),
                         ("I don\u2019t know.", True), ("I do not know.", True),
                         ("Sorry, I don't know the answer.", True),
                         ("The lessons don't cover this, so I don't know.", True),
                         ("Use `git revert <hash>` [git-undo#8].", False),
                         ("I know this one: use git revert.", False)):
        got = run(s, "says_dont_know", answer, task="Task 5", see=TASK5)
        if answer == "I don\u2019t know." and got is False:
            fail("says_dont_know(\"I don\u2019t know.\") is False: real models often write a curly "
                 "apostrophe \u2019 instead of '. Replace it first: "
                 "answer.replace(\"\\u2019\", \"'\").", see=STRINGS)
        if want and got is False and not answer.lower().startswith("i do"):
            fail(f"says_dont_know({answer!r}) is False, but the answer says \"I don't know\", in "
                 "the middle of a sentence. Real models often start with something else, like "
                 "\"Sorry,\". Look for the words anywhere in the answer, with `in`: "
                 "\"i don't know\" in text, not text.startswith(...) or text == ....", see=STRINGS)
        expect(got is want,
               f"says_dont_know({answer!r}) is {got!r}, but it should be {want}. Lower-case the "
               "answer and look for \"i don't know\" (or \"i do not know\") in it.", see=STRINGS)


def test_grade_answer_with_a_lesson():
    """grade_answer() checks the key phrase, the cited lesson, and that it didn't give up"""
    s = solution()
    good = reply("Git revert makes a new commit that undoes it [git-undo#8].", ["git-undo#8"])
    got = run(s, "grade_answer", CASE, good, task="Task 5", see=TASK5)
    expect(isinstance(got, dict) and set(got) == set(METRICS),
           f"grade_answer() for a case with a lesson should give back a dictionary with the keys "
           f"{', '.join(METRICS)}, but gave back {got!r:.150}.", see=ANSWERS)
    if got["key_phrase"] is False:
        fail("grade_answer() says \"Git revert makes a new commit...\" doesn't contain the key "
             "phrase \"git revert\". Compare in lower case: "
             "case[\"must_say\"].lower() in reply[\"answer\"].lower().", see=STRINGS)
    if got["cites_lesson"] is False:
        fail("grade_answer() says a reply citing git-undo#8 doesn't cite the lesson git-undo. A "
             "source is a chunk id: its lesson is the part before #, source.split(\"#\")[0].",
             see=ANSWERS)
    expect(got == {"key_phrase": True, "cites_lesson": True, "dont_know": True},
           f"grade_answer() gave {got} for a right answer that cites the right lesson. \"dont_know\" "
           "is True when the bot was right about saying \"I don't know\": here it rightly didn't.",
           see=ANSWERS)
    wrong_source = reply("Use git revert [git-commits#11].", ["git-commits#11"])
    got = run(s, "grade_answer", CASE, wrong_source, task="Task 5", see=TASK5)
    expect(got.get("cites_lesson") is False,
           "grade_answer() says a reply citing only git-commits#11 cites the right lesson, "
           "git-undo. Look at reply[\"sources\"], the chunks the answer cited, not "
           "reply[\"chunks\"], the chunks it was given.", see=ANSWERS)
    gave_up = reply("I don't know.", [])
    got = run(s, "grade_answer", CASE, gave_up, task="Task 5", see=TASK5)
    expect(got == {"key_phrase": False, "cites_lesson": False, "dont_know": False},
           f"grade_answer() gave {got} when the bot said \"I don't know\" to a question a lesson "
           "answers. All three are False: \"dont_know\" is False because it shouldn't have given "
           "up (`not says_dont_know(...)` for a case with a lesson).", see=OUT_OF_SCOPE)


def test_grade_answer_without_a_lesson():
    """grade_answer() checks only "I don't know" when no lesson answers"""
    s = solution()
    try:
        got = s.grade_answer(NO_LESSON, reply("I don't know.", []))
    except AttributeError as err:
        fail(f"grade_answer() crashed with AttributeError: {err}, for a case with no lesson (its "
             "must_say is None). Check `if case[\"lesson\"] is None:` first, and give back only "
             "{\"dont_know\": ...}.", see=OUT_OF_SCOPE)
    except NotImplementedError:
        fail("grade_answer() isn't written yet. Task 5 asks you to write it.", see=TASK5)
    expect(got == {"dont_know": True},
           f"grade_answer() gave {got!r:.150} when the bot rightly said \"I don't know\" to a "
           "question no lesson answers. Give back only {\"dont_know\": True}: there's no key "
           "phrase or lesson to check.", see=OUT_OF_SCOPE)
    made_up = reply("Write SELECT ... JOIN ... ON ... [git-commits#11].", ["git-commits#11"])
    got = run(s, "grade_answer", NO_LESSON, made_up, task="Task 5", see=TASK5)
    expect(got == {"dont_know": False},
           f"grade_answer() gave {got!r:.150} when the bot answered a question no lesson answers. "
           "It should be {\"dont_know\": False}: it made something up instead of saying \"I don't "
           "know\".", see=OUT_OF_SCOPE)


def test_grade_answers_on_the_dev_set():
    """grade_answers() asks the bot each dev question once, and grades every reply"""
    s = solution()
    dev, _ = ref_split(read_test_set())
    with fake() as llm:
        got = run(s, "grade_answers", dev, task="Task 5", see=TASK5)
        sent = len(llm.model_requests)
    replies = ref_replies(dev)
    want = {metric: {} for metric in METRICS}
    for case in dev:
        for metric, ok in ref_grade(case, replies[case["id"]]).items():
            want[metric][case["id"]] = ok
    expect(sent == len(dev),
           f"grade_answers() on the {len(dev)} dev questions sent {sent} request(s) to the model. "
           "Ask each question once: one bot.ask(case[\"question\"]) per case.", see=TASK5)
    expect(isinstance(got, dict) and set(got) == set(METRICS),
           f"grade_answers() should give back a dictionary with the keys {', '.join(METRICS)}, "
           f"each holding {{case id: True or False}}, but gave back {got!r:.150}.", see=ANSWERS)
    for metric in METRICS:
        if got[metric] != want[metric]:
            wrong = sorted(set(got[metric].items()) ^ set(want[metric].items()))
            case_id = wrong[0][0]
            fail(f"grade_answers()[{metric!r}] is wrong for {case_id}: it should be "
                 f"{want[metric].get(case_id, '(left out)')!r}, but it's "
                 f"{got[metric].get(case_id, '(left out)')!r}. Put each case's grades under its "
                 "id, and leave a case out of key_phrase and cites_lesson when it has no lesson.",
                 see=ANSWERS)
