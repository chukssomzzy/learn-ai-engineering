"""Write a judge prompt"""

from _checks import (ENV, RUBRIC_STUB, RUBRICS, TASK1, VERDICTS, by_id, chunks_of, fake,
                     judge_requests, read_answers, run, solution, text_of)

from course.testing import expect, expect_env_not_tracked, fail

GOOD = '{"verdict": "good", "reason": "Correct and cited."}'


def test_no_env_file_is_tracked():
    """Git doesn't track a .env file"""
    expect_env_not_tracked(see=ENV)


def test_rubric_is_written():
    """RUBRIC says what makes an answer good or bad"""
    s = solution()
    rubric = s.RUBRIC
    expect(isinstance(rubric, str) and rubric.strip() != RUBRIC_STUB,
           "RUBRIC still holds the starter's placeholder. Task 1 asks you to replace it with your "
           "judge's instructions: what the bot must do, and what makes an answer good or bad.",
           see=RUBRICS)
    text = rubric.lower()
    expect("good" in text,
           "Your RUBRIC never says \"good\". The judge answers \"good\" or \"bad\", so the rubric "
           "must say when an answer is good.", see=RUBRICS)
    expect("bad" in text,
           "Your RUBRIC never says \"bad\". Say what makes an answer bad too (or \"otherwise it is "
           "bad\"): a judge with only one side of the rule guesses the other.", see=RUBRICS)
    expect(len(rubric.split()) >= 30,
           f"Your RUBRIC is only {len(rubric.split())} words. A rubric lists the rules an answer "
           "must meet, one by one: that it answers from the extracts, cites them, and says \"I "
           "don't know\" when they don't answer. See the lesson's example.", see=RUBRICS)


def test_judge_messages():
    """judge_messages() sends the rubric, then the question, the chunks and the answer"""
    s = solution()
    entry = by_id(read_answers(), "a07")
    chunks = chunks_of(entry["chunks"])
    got = run(s, "judge_messages", entry["question"], chunks, entry["answer"], task="Task 1",
              see=TASK1)
    if not (isinstance(got, list) and got and all(isinstance(m, dict) for m in got)):
        fail(f"judge_messages() should give back a list of messages, each a dictionary with "
             f"\"role\" and \"content\", but gave back {got!r:.150}.", see=RUBRICS)
    expect(got[0].get("role") == "system" and got[0].get("content") == s.RUBRIC,
           "The first message from judge_messages() should be the rubric, as the system message: "
           "{\"role\": \"system\", \"content\": RUBRIC}.", see=RUBRICS)
    last = got[-1]
    expect(last.get("role") == "user" and isinstance(last.get("content"), str),
           "The last message from judge_messages() should be one user message, "
           "{\"role\": \"user\", \"content\": ...}, holding what the judge grades.", see=RUBRICS)
    content = last["content"]
    expect(entry["question"] in content,
           "Your user message doesn't contain the question. The judge can't tell whether an "
           "answer answers the question without seeing it.", see=RUBRICS)
    expect(entry["answer"] in content,
           "Your user message doesn't contain the answer to grade, word for word. Put `answer` in "
           "it, between delimiters like <answer> and </answer>.", see=RUBRICS)
    for chunk in chunks:
        expect(chunk["text"] in content,
               f"Your user message doesn't contain the text of {chunk['id']}, one of the chunks "
               "the bot was given. Put every chunk's text in it: the judge checks the answer "
               "against them.", see=RUBRICS)
        expect(chunk["id"] in content,
               f"Your user message has the chunks' texts but not their ids, like {chunk['id']}. "
               "The answer cites chunks by id, so the judge needs the ids to check citations.",
               see=RUBRICS)


def test_parse_verdict():
    """parse_verdict() reads a good reply, and gives back None for anything else"""
    s = solution()
    got = run(s, "parse_verdict", GOOD, task="Task 1", see=TASK1)
    expect(got == {"verdict": "good", "reason": "Correct and cited."},
           f"parse_verdict({GOOD!r}) gave back {got!r}, but it should be the dictionary "
           "{\"verdict\": \"good\", \"reason\": \"Correct and cited.\"}: json.loads the text.",
           see=VERDICTS)
    for text, why in (("It looks good to me.", "isn't JSON at all"),
                      ('{"verdict": "mostly good", "reason": "ok"}', "has a verdict that isn't good or bad"),
                      ('{"verdict": "bad"}', "has no reason"),
                      ('["good", "fine"]', "is a list, not an object"),
                      ('{"verdict": "good", "reason": "Fine', "is cut off in the middle")):
        try:
            got = s.parse_verdict(text)
        except NotImplementedError:
            fail("parse_verdict() isn't written yet. Task 1 asks you to write it.", see=TASK1)
        except Exception as err:  # noqa: BLE001 - explained to the learner
            fail(f"parse_verdict({text!r}) crashed with {type(err).__name__}: {err}. A reply that "
                 f"{why} isn't a verdict: give back None. Catch the ValueError json.loads raises, "
                 "and check the shape before you use it.", see=VERDICTS)
        expect(got is None,
               f"parse_verdict({text!r}) gave back {got!r}, but that reply {why}, so it isn't a "
               "verdict you can count: give back None.", see=VERDICTS)
    fenced = "```json\n" + GOOD + "\n```"
    got = run(s, "parse_verdict", fenced, task="Task 1", see=TASK1)
    expect(got is None or got == {"verdict": "good", "reason": "Correct and cited."},
           f"parse_verdict() gave back {got!r} for a verdict wrapped in ```json fences. Give back "
           "None (judge() then asks again), or the verdict inside the fences.", see=VERDICTS)


def test_judge_grades_one_answer():
    """judge() asks the model once, with VERDICT as response_format, and gives back its verdict"""
    s = solution()
    entry = by_id(read_answers(), "a01")
    chunks = chunks_of(entry["chunks"])
    with fake() as llm:
        got = run(s, "judge", entry["question"], chunks, entry["answer"], task="Task 1", see=TASK1)
        sent = judge_requests(llm)
        everything = llm.model_requests
    expect(everything and (everything[0]["body"] or {}).get("response_format") == s.VERDICT,
           "judge() didn't send VERDICT as the response_format. Call "
           "bot.chat(messages, response_format=VERDICT), so the model answers in that shape.",
           see=VERDICTS)
    expect(len(everything) == 1 and len(sent) == 1,
           f"judge() sent {len(everything)} request(s) to the model for an answer whose verdict "
           "came back fine: send one, with bot.chat(messages, response_format=VERDICT).", see=TASK1)
    expect(entry["answer"] in text_of(sent[0]),
           "judge() didn't send the answer to the model. Build the messages with "
           "judge_messages(question, chunks, answer).", see=TASK1)
    expect(isinstance(got, dict) and got.get("verdict") == "good" and isinstance(got.get("reason"), str),
           f"judge() gave back {got!r:.200}, but the fake model's verdict on this answer is "
           "{\"verdict\": \"good\", \"reason\": ...}. Give back what parse_verdict() reads from the "
           "reply.", see=TASK1)


def test_judge_asks_again_once():
    """judge() asks once more when it can't read the reply"""
    s = solution()
    entry = by_id(read_answers(), "a17")  # the fake wraps this verdict in ```json fences
    chunks = chunks_of(entry["chunks"])
    with fake() as llm:
        got = run(s, "judge", entry["question"], chunks, entry["answer"], task="Task 1", see=TASK1)
        sent = len(llm.model_requests)
    expect(sent <= 2,
           f"judge() sent {sent} requests for one answer. Ask again at most once: a model that "
           "fails twice will probably fail a third time too, and every try costs a call.",
           see=VERDICTS)
    expect(isinstance(got, dict) and got.get("verdict") == "good",
           f"judge() gave back {got!r:.200} for a17. The fake model's first reply to it is the "
           "verdict wrapped in ```json fences, which json.loads can't read. When parse_verdict() "
           "gives back None, send the messages again with the reply and RETRY added (an "
           "assistant message, then a user message), and read the second reply.", see=VERDICTS)
    reply = "The answer looks fine to me, nicely done."
    with fake({"rules": [], "default": {"text": reply}}) as llm:
        got = run(s, "judge", entry["question"], chunks, entry["answer"], task="Task 1", see=TASK1)
        sent = llm.model_requests
    expect(len(sent) == 2,
           f"judge() sent {len(sent)} request(s) to a model that never answers with JSON. It "
           "should ask twice: the first time, then once more with RETRY.", see=VERDICTS)
    messages = (sent[-1]["body"] or {}).get("messages") or []
    expect(any(m.get("role") == "assistant" and m.get("content") == reply for m in messages)
           and messages[-1].get("content") == s.RETRY,
           "When judge() asks again, send the same messages plus two more: the model's reply, as "
           "{\"role\": \"assistant\", \"content\": text}, then {\"role\": \"user\", \"content\": "
           "RETRY}. The model then sees what it got wrong.", see=VERDICTS)
    expect(isinstance(got, dict) and got.get("verdict") is None and isinstance(got.get("reason"), str),
           f"judge() gave back {got!r:.200} when neither reply was a verdict. Give back "
           "{\"verdict\": None, \"reason\": ...}, with a reason that says the reply couldn't be "
           "read, so the report can leave it out instead of crashing.", see=VERDICTS)
