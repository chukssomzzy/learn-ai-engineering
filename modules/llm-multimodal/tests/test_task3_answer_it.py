"""Answer it"""

from _checks import (QUESTION_WORDS, SENDING, TASK3, assistant, fake, overlap, question, recorded,
                     run, screenshot, short, words)

from course.testing import expect, fail

QUESTION = "Why was my push rejected, and how do I fix it?"


def test_answer_without_a_description():
    """answer(question) sends ANSWER_SYSTEM and the question, and gives back the reply"""
    a = assistant()
    with fake() as llm:
        got = run(a, "answer", QUESTION, task="Task 3", see=TASK3)
        sent = list(llm.model_requests)
    expect(len(sent) == 1, f"answer() sent {len(sent)} requests, but an answer is one call.",
           see=TASK3)
    messages = sent[0]["body"]["messages"]
    want = [{"role": "system", "content": a.ANSWER_SYSTEM}, {"role": "user", "content": QUESTION}]
    expect(messages == want,
           f"answer(question) sent {short(messages)}, but with no description it should send two "
           "messages: {\"role\": \"system\", \"content\": ANSWER_SYSTEM}, then {\"role\": \"user\", "
           "\"content\": question}.", see=TASK3)
    expect(got == recorded("answer-without-screenshot"),
           f"answer() gave back {short(got)}, but the model's reply was "
           f"{short(recorded('answer-without-screenshot'))}. Give back what chat() gives back.",
           see=TASK3)


def test_answer_with_a_description():
    """answer(question, description) puts the description in its own message, before the question"""
    a = assistant()
    description = recorded("describe-screenshot")
    with fake() as llm:
        got = run(a, "answer", QUESTION, description, task="Task 3", see=TASK3)
        messages = llm.model_requests[-1]["body"]["messages"]
    if len(messages) == 2 and description in str(messages[0].get("content")):
        fail("answer() put the description in the system prompt. The system prompt says how to "
             "answer, the same every time; the description is what the user brings: send it as a "
             "user message, SCREENSHOT_NOTE + description, between the system prompt and the "
             "question.", see=TASK3)
    if len(messages) == 2:
        fail(f"answer(question, description) sent 2 messages: {short(messages)}. Send three: "
             "ANSWER_SYSTEM, then {\"role\": \"user\", \"content\": SCREENSHOT_NOTE + "
             "description}, then the question on its own, as the last message.", see=TASK3)
    expect(len(messages) == 3,
           f"answer(question, description) sent {len(messages)} messages, but it should send three: "
           "the system prompt, the description, the question.", see=TASK3)
    expect(messages[0] == {"role": "system", "content": a.ANSWER_SYSTEM},
           f"answer()'s first message is {short(messages[0])}: it should be ANSWER_SYSTEM.",
           see=TASK3)
    if messages[1] == {"role": "user", "content": QUESTION}:
        fail("answer() sent the question before the description. The model reads in order: give "
             "it what it needs to know first (the description), then the question, last.",
             see=TASK3)
    expect(messages[1] == {"role": "user", "content": a.SCREENSHOT_NOTE + description},
           f"answer()'s second message is {short(messages[1])}, but it should be {{\"role\": "
           "\"user\", \"content\": SCREENSHOT_NOTE + description}: the note, then the description, "
           "exactly.", see=TASK3)
    expect(messages[2] == {"role": "user", "content": QUESTION},
           f"answer()'s last message is {short(messages[2])}: it should be the question, "
           "{\"role\": \"user\", \"content\": question}.", see=TASK3)
    expect(got == recorded("answer-with-screenshot"),
           f"answer() gave back {short(got)}, but the model's reply was "
           f"{short(recorded('answer-with-screenshot'))}.", see=TASK3)


def test_assist_uses_eyes_and_ears():
    """assist() describes the screenshot, transcribes the question, and answers it with both"""
    a = assistant()
    with fake() as llm:
        got = run(a, "assist", screenshot(), question(), task="Task 3", see=TASK3)
        sent = list(llm.model_requests)
    expect(isinstance(got, dict) and all(k in got for k in ("description", "heard", "answer")),
           f"assist() gave back {short(got)}, but it should give back a dictionary with "
           "\"description\", \"heard\" and \"answer\".", see=TASK3)
    expect(len(sent) == 2,
           f"assist() sent {len(sent)} requests to the model, but it should send two: "
           "describe_image() (with the image), then answer() (the transcript and the "
           "description). Whisper runs on your computer, with no request.", see=TASK3)
    expect(sent[0]["images"] and not sent[1]["images"],
           "assist()'s first request should carry the screenshot (describe_image), and its second "
           "only text (answer).", see=TASK3)
    description = recorded("describe-screenshot")
    expect(got["description"] == description,
           f"assist()'s \"description\" is {short(got['description'])}: it should be what "
           "describe_image(image_path) gave back.", see=TASK3)
    heard = got["heard"]
    expect(isinstance(heard, dict) and "text" in heard,
           f"assist()'s \"heard\" is {short(heard)}: it should be the whole dictionary "
           "transcribe(audio_path) gave back.", see=TASK3)
    messages = sent[1]["body"]["messages"]
    last = messages[-1].get("content")
    if isinstance(last, dict) or "'text':" in str(last):
        fail("assist() passed transcribe()'s whole dictionary to answer() as the question. Pass "
             "only its text: answer(heard[\"text\"], description).", see=TASK3)
    expect(overlap(QUESTION_WORDS, words(last)) >= 0.8,
           f"assist()'s answer request ends with {short(last)}, but it should end with the "
           "transcript of question.wav: answer(heard[\"text\"], description).", see=TASK3)
    expect(len(messages) == 3 and description in str(messages[1].get("content")),
           "assist() asked the question without the screenshot's description: the model can't see "
           "the error then, and has to guess. Pass the description to answer(): "
           "answer(heard[\"text\"], description).", see=TASK3)
    expect(got["answer"] == recorded("answer-with-screenshot"),
           f"assist()'s \"answer\" is {short(got['answer'])}: it should be what answer() gave "
           "back.", see=TASK3)
    expect(sent[0]["rule"] != "default" and sent[1]["rule"] != "default",
           "The fake model had no recorded reply for one of assist()'s requests.", see=SENDING)
