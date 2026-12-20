"""Generate and filter extra examples"""

import copy
import json

from _checks import (ENV, FAKE, FILTERING, GENERATED_REASONS, READING, SEEDS, SYNTHETIC, TASK4, counts, fake,
                     get_function, module_dir, pair, reference, ref_filter, ref_messages, ref_weakest, run, short,
                     solution)

from course.testing import FriendlyFailure, expect, expect_env_not_tracked, fail


def rows(spec):
    """Rows from {lesson: how many}."""
    return [{"id": f"{lesson}-{n}", "question": f"Question {n} about {lesson}?", "lesson": lesson}
            for lesson, many in spec.items() for n in range(many)]


def test_no_env_file_is_committed():
    """no .env file is committed"""
    expect_env_not_tracked(see=ENV)


def test_weakest_lessons():
    """weakest_lessons() picks the lessons with the fewest rows, ties by name"""
    s = solution()
    cases = [
        ({"git-undo": 5, "git-commits": 2, "python-dicts": 2, "git-branches": 9, "git-conflicts": 7,
          "python-errors": 8, "python-functions": 6, "python-testing": 4}, {}),
        ({"git-undo": 1, "git-commits": 3, "git-branches": 3, "git-conflicts": 3, "python-dicts": 3,
          "python-errors": 3, "python-functions": 3}, {"n": 2}),
        ({lesson: 2 for lesson in ("git-undo", "git-commits", "git-branches")}, {"n": 4}),
    ]
    for spec, kwargs in cases:
        given = rows(spec)
        shown = ", ".join(f"{k}={v}" for k, v in kwargs.items())
        call = f"weakest_lessons(rows{', ' + shown if shown else ''})"
        got = run(s, "weakest_lessons", given, task="Task 4", see=TASK4, **kwargs)
        want = ref_weakest(given, **kwargs)
        if got == want:
            continue
        if isinstance(got, list) and sorted(got) == sorted(want):
            fail(f"{call} gave {got}, the right lessons in the wrong order. Sort by the count "
                 "first and the name second: `key=lambda lesson: (counts[lesson], lesson)`.",
                 see=SYNTHETIC)
        missing = [lesson for lesson in want if lesson not in spec]
        if missing and isinstance(got, list) and not any(lesson in got for lesson in missing):
            fail(f"{call} gave {got}, but {', '.join(missing)} has NO rows at all, so it's the "
                 "weakest. Count every lesson in LESSONS, starting each at 0: "
                 "`counts = {lesson: 0 for lesson in LESSONS}`.", see=SYNTHETIC)
        fail(f"{call} gave {short(got)}, but the rows have {spec} of each lesson, so it should "
             f"give {want}: the n lessons with the fewest rows, fewest first, a tie going to the "
             "name that comes first.", see=SYNTHETIC)


def test_generation_messages():
    """generation_messages() fills in GENERATE_PROMPT with the lesson, n and the examples"""
    s = solution()
    examples = [{"id": "e1", "question": "What does git stash do?", "lesson": "git-branches"},
                {"id": "e2", "question": "What is a merge commit?", "lesson": "git-branches"}]
    for kwargs in ({}, {"n": 5}):
        shown = ", n=5" if kwargs else ""
        got = run(s, "generation_messages", "git-branches", examples, task="Task 4", see=TASK4,
                  **kwargs)
        want = ref_messages(s.GENERATE_PROMPT, "git-branches", examples, **kwargs)
        if got == want:
            continue
        call = f"generation_messages(\"git-branches\", examples{shown})"
        if not (isinstance(got, list) and len(got) == 1 and isinstance(got[0], dict)
                and got[0].get("role") == "user"):
            fail(f"{call} should give back a list of one message, "
                 "[{\"role\": \"user\", \"content\": ...}], but gave back "
                 f"{short(got)}.", see=SYNTHETIC)
        content = str(got[0].get("content"))
        want_content = want[0]["content"]
        for example in examples:
            if f"- {example['question']}\n" not in content + "\n":
                fail(f"{call}'s message doesn't have the line \"- {example['question']}\". Put "
                     "each example's question on a line of its own, starting with \"- \": "
                     "`\"\\n\".join(f\"- {row['question']}\" for row in examples)`.",
                     see=SYNTHETIC)
        if kwargs and "Write 5 new questions" not in content:
            fail(f"{call} didn't ask for 5 questions. Fill in {{n}} with the parameter n, not "
                 "PER_LESSON.", see=SYNTHETIC)
        fail(f"{call}'s message isn't GENERATE_PROMPT filled in. It should be exactly "
             f"`GENERATE_PROMPT.format(lesson=lesson, examples=lines, n=n)`, which starts "
             f"{want_content[:60]!r}... (yours starts {content[:60]!r}).", see=SYNTHETIC)


PARSE_OK = [
    ('{"questions": [{"question": "What is HEAD?", "lesson": "git-branches"}]}', "plain JSON"),
    ('```json\n{"questions": [{"question": "What is HEAD?", "lesson": "git-branches"}]}\n```',
     "JSON in a ```json fence"),
    ('```\n{"questions": []}\n```', "JSON in a plain ``` fence"),
    ('  {"questions": [{"q": 1}]}\n', "JSON with spaces around it"),
]
PARSE_BAD = [
    ("Sure! Here are some questions: What is HEAD?", "a reply that isn't JSON"),
    ('{"items": [{"question": "What is HEAD?"}]}', "JSON with no \"questions\""),
    ('{"questions": "What is HEAD?"}', "\"questions\" that isn't a list"),
    ('["What is HEAD?"]', "a JSON list, not an object"),
]


def test_parse_questions():
    """parse_questions() reads the JSON reply, with or without a ``` fence, and raises ValueError for anything else"""
    s = solution()
    func = get_function(s, "parse_questions")
    for reply, what in PARSE_OK:
        fenced = reply.strip().startswith("```")
        try:
            got = func(reply)
        except NotImplementedError:
            fail("parse_questions() isn't written yet. Task 4 asks you to replace its "
                 "`raise NotImplementedError` line with your code.", see=TASK4)
        except ValueError as err:
            fail(f"parse_questions() of {what} raised ValueError: {err}. "
                 + ("Real models often wrap JSON in a ``` fence, which json.loads can't read. "
                    "Remove the fence first: reply.strip().removeprefix(\"```json\")"
                    ".removeprefix(\"```\").removesuffix(\"```\"), then json.loads."
                    if fenced else "This reply is the JSON asked for: give back its "
                    "\"questions\" list."), see=FILTERING)
        except Exception as err:  # noqa: BLE001 - explained to the learner
            fail(f"parse_questions() of {what} crashed with {type(err).__name__}: {err}. Try "
                 "the same call at the prompt to see the whole traceback.", see=READING)
        want = json.loads(reply.strip().removeprefix("```json").removeprefix("```")
                          .removesuffix("```"))["questions"]
        expect(got == want,
               f"parse_questions() of {what} gave {short(got)}, but should give the list under "
               f"\"questions\": {short(want)}. Remove the fence with .removeprefix(\"```json\"), "
               ".removeprefix(\"```\") and .removesuffix(\"```\") (after .strip()), then "
               "json.loads.", see=FILTERING)
    for reply, what in PARSE_BAD:
        try:
            got = func(reply)
        except NotImplementedError:
            fail("parse_questions() isn't written yet.", see=TASK4)
        except ValueError:
            continue
        except Exception as err:  # noqa: BLE001 - explained to the learner
            fail(f"parse_questions() of {what} raised {type(err).__name__}: {err}. Raise "
                 "ValueError for every reply you can't use (json.loads already raises a "
                 "ValueError for text that isn't JSON), so generate() can count it as "
                 "\"not_json\".", see=FILTERING)
        fail(f"parse_questions() of {what} gave back {short(got)}, but it should raise "
             "ValueError: check that the JSON is a dictionary whose \"questions\" is a list.",
             see=FILTERING)


HELD_OUT = [{"id": "h1", "question": "What is a merge commit?", "lesson": "git-branches",
             "split": "held_out"}]
KNOWN_ROW = "How do I delete a merged branch?"
ITEMS = [
    {"question": "How do I see every branch I have?", "lesson": "git-branches"},
    {"question": "What does git switch -c do?", "lesson": "git-branches"},
    {"text": "How do I rename a branch?", "lesson": "git-branches"},
    "How do I list branches?",
    {"question": None, "lesson": "git-branches"},
    {"question": "How do I undo a commit I pushed?", "lesson": "git-undo"},
    {"question": "Branches?", "lesson": "git-branches"},
    {"question": " ".join(["very"] * 31) + " long?", "lesson": "git-branches"},
    {"question": "what is a MERGE commit", "lesson": "git-branches"},
    {"question": "How do I delete a merged branch", "lesson": "git-branches"},
    {"question": "how do I see every branch I have", "lesson": "git-branches"},
    {"question": "  Why did Git make a merge commit this time?  ", "lesson": "git-branches"},
    {"question": "How do I merge a branch into main?"},
    {"question": "How do I merge a branch into main?", "lesson": 3},
    {"question": "What is a merge commit?", "lesson": "git-undo"},
    {"question": "What's a branch?", "lesson": "git-branches"},
    {"question": "Can branches be renamed?", "lesson": "git-branches"},
    {"question": "Why " + " ".join(["really"] * 28) + " branch?", "lesson": "git-branches"},
    {"question": "Why " + " ".join(["really"] * 29) + " branch?", "lesson": "git-branches"},
]


def test_filter_generated():
    """filter_generated() keeps what passes every filter and counts what each one drops"""
    s = solution()
    from _checks import ref_normalise
    known = {ref_normalise(KNOWN_ROW)}
    want_known = set(known)
    items = copy.deepcopy(ITEMS)
    call = "filter_generated(items, \"git-branches\", known, held_out)"
    got = run(s, "filter_generated", items, "git-branches", known, HELD_OUT, task="Task 4",
              see=TASK4)
    kept, dropped = pair(got, "filter_generated", call, TASK4)
    dropped = counts(dropped, call, TASK4)
    want_kept, want_dropped = ref_filter(copy.deepcopy(ITEMS), "git-branches", want_known, HELD_OUT)
    if dropped.get("duplicate", 0) < want_dropped["duplicate"] and (
            known == {ref_normalise(KNOWN_ROW)}):
        fail(f"{call} kept \"how do I see every branch I have\", a repeat of a question it had "
             "just kept. Add each kept question's normalised text to known "
             "(`known.add(normalise(question))`), so a repeat later in the reply counts as a "
             "duplicate.", see=FILTERING)
    if dropped.get("schema", 0) < want_dropped["schema"]:
        fail(f"{call} dropped {dropped.get('schema', 0)} item(s) for \"schema\", but "
             f"{want_dropped['schema']} aren't a dictionary with a text \"question\" and a text "
             "\"lesson\": a model can send a string, a missing key, a null or a number. Check "
             "`isinstance(item, dict)`, then that both `item.get(\"question\")` and "
             "`item.get(\"lesson\")` are `str`, first, so nothing crashes.", see=FILTERING)
    if dropped != want_dropped:
        extra = sorted(set(dropped) - set(GENERATED_REASONS))
        fail(f"{call} counted {dropped}, but it should count {want_dropped}. "
             + (f"Use only the reasons in GENERATED_REASONS, not {extra}. " if extra else "")
             + "Each item is dropped for the first filter it fails, in the order schema, "
             "wrong_lesson, length (MIN_WORDS to MAX_WORDS words, both allowed), held_out, "
             "duplicate.", see=FILTERING)
    if kept != want_kept:
        if [row.get("question") for row in kept if isinstance(row, dict)] == [
                row["question"] for row in want_kept] or len(kept) != len(want_kept):
            fail(f"{call} kept {short(kept)}, but should keep {want_kept}: each kept row is "
                 "exactly {\"question\": ..., \"lesson\": ...}.", see=FILTERING)
        fail(f"{call} kept {short(kept)}, but should keep {want_kept}. Keep each question with "
             "`.strip()` on it, so spaces at the ends are gone.", see=FILTERING)
    expect(known == want_known,
           f"After {call}, known should hold the normalised text of the question it started with "
           f"and of every question kept, but it holds {sorted(known)}.", see=FILTERING)


def check_requests(s, sent, ref):
    lessons = ref_weakest(ref["train"])
    expect(len(sent) == len(lessons),
           f"generate() sent {len(sent)} request(s) to the model, but it should send one for each "
           f"of the {len(lessons)} weakest lessons in train ({', '.join(lessons)}).", see=SYNTHETIC)
    for request, lesson in zip(sent, lessons):
        body = request["body"] or {}
        examples = [row for row in ref["train"] if row["lesson"] == lesson][:SEEDS]
        want = ref_messages(s.GENERATE_PROMPT, lesson, examples)
        if body.get("messages") != want:
            text = json.dumps(body.get("messages"))
            if lesson not in text:
                fail(f"generate()'s request number {sent.index(request) + 1} should ask for "
                     f"{lesson}, the next weakest lesson in train, but its message doesn't name "
                     "it. Loop over weakest_lessons(train).", see=SYNTHETIC)
            fail(f"generate()'s request for {lesson} should show the model the first {SEEDS} "
                 f"train rows of {lesson} as examples: "
                 f"`[row for row in train if row[\"lesson\"] == lesson][:SEEDS]`, given to "
                 "generation_messages(lesson, examples).", see=SYNTHETIC)
        expect(body.get("response_format") == s.QUESTIONS,
               "generate() didn't send QUESTIONS as the response_format. Call "
               "chat(messages, response_format=QUESTIONS), so the model knows the shape to send.",
               see=SYNTHETIC)


def test_generate_on_the_fake_model():
    """generate() asks the model for each weakest lesson, and keeps 15 of its 24 questions"""
    s = solution()
    ref = reference()
    crash = None
    with fake() as llm:
        try:
            got = run(s, "generate", copy.deepcopy(ref["train"]), copy.deepcopy(ref["validation"]),
                      ref["held_out"], task="Task 4", see=TASK4)
        except FriendlyFailure as err:  # the requests may explain it better: check them first
            crash = err
        sent = llm.model_requests
    if crash is not None and not sent:
        raise crash
    check_requests(s, sent, ref)
    if crash is not None:
        raise crash
    kept, dropped = pair(got, "generate", "generate(train, validation, held_out)", TASK4)
    dropped = counts(dropped, "generate(train, validation, held_out)", TASK4)
    if dropped.get("duplicate", 0) < ref["gen_dropped"].get("duplicate", 0):
        fail("generate() kept a question the data already has. Start known with the "
             "normalised questions of BOTH train and validation: a generated question in train "
             "that copies a validation one is leakage too.", see=FILTERING)
    expect(dropped == ref["gen_dropped"],
           f"generate() counted {dropped}, but on the fake model it should count "
           f"{ref['gen_dropped']}. Add up each lesson's counts from filter_generated().",
           see=FILTERING)
    expect(kept == ref["generated"],
           f"generate() kept {len(kept) if isinstance(kept, list) else short(kept)} rows, but "
           f"should keep {len(ref['generated'])}: every lesson's kept rows, in order.",
           see=FILTERING)


def test_generate_drops_questions_already_in_validation():
    """generate() drops a question the validation set already has"""
    s = solution()
    ref = reference()
    copied = dict(ref["generated"][0], id="v-copy")
    with fake():
        got = run(s, "generate", copy.deepcopy(ref["train"]),
                  copy.deepcopy(ref["validation"]) + [copied], ref["held_out"],
                  task="Task 4", see=TASK4)
    kept, _ = pair(got, "generate", "generate(train, validation, held_out)", TASK4)
    if any(isinstance(row, dict) and row.get("question") == copied["question"] for row in kept):
        fail(f"generate() kept {short(copied['question'])}, but the validation set already has "
             "it. Start known with the normalised questions of BOTH train and validation: a "
             "generated question in train that copies a validation one is leakage too.",
             see=FILTERING)


def test_generate_counts_a_reply_that_isnt_json():
    """generate() counts a reply that isn't JSON as "not_json", and carries on"""
    s = solution()
    ref = reference()
    script = json.loads((module_dir() / "fake_llm.json").read_text(encoding="utf-8"))
    script["rules"][0]["reply"] = {"text": "Sorry, I can't write questions about that."}
    with fake(script):
        func = get_function(s, "generate")
        try:
            got = func(copy.deepcopy(ref["train"]), copy.deepcopy(ref["validation"]),
                       ref["held_out"])
        except NotImplementedError:
            fail("generate() isn't written yet.", see=TASK4)
        except ValueError as err:
            fail(f"generate() crashed with ValueError ({err}) when the model's reply wasn't JSON. "
                 "Wrap parse_questions(reply) in try/except ValueError: count "
                 "dropped[\"not_json\"] += 1 and `continue` with the next lesson.", see=FILTERING)
        except Exception as err:  # noqa: BLE001 - explained to the learner
            fail(f"generate() crashed with {type(err).__name__}: {err} when the model's reply "
                 "wasn't JSON.", see=FILTERING)
    kept, dropped = pair(got, "generate", "generate(train, validation, held_out)", TASK4)
    expect(counts(dropped, "generate()", TASK4).get("not_json") == 1,
           f"When one reply isn't JSON, generate() should count it once as \"not_json\", but its "
           f"counts were {dropped}.", see=FILTERING)
    expect(isinstance(kept, list) and len(kept) == 10,
           "When the first lesson's reply isn't JSON, generate() should still keep the other "
           f"two lessons' good questions (10), but it kept {short(kept)}.", see=FILTERING)


__all__ = ["FAKE"]
