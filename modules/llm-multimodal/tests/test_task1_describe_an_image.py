"""Describe an image"""

import base64
import shutil

from _checks import (READING, SENDING, TASK1, assistant, fake, raises, recorded, run, screenshot,
                     short)

from course.testing import expect, fail

# A JPEG and a WEBP file's first bytes: enough for image_part() (it doesn't decode images).
JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + bytes(64)
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + bytes(64)


def url_of(part, call):
    if not isinstance(part, dict):
        fail(f"{call} gave back {short(part)}, but it should give back a content part, a "
             "dictionary: {\"type\": \"image_url\", \"image_url\": {\"url\": \"data:...\"}}.",
             see=SENDING)
    if part.get("type") != "image_url":
        fail(f"{call} gave back a part whose \"type\" is {part.get('type')!r}. An image part's "
             "type is \"image_url\" (OpenAI's name, which Gemini and Ollama use too).", see=SENDING)
    inner = part.get("image_url")
    if isinstance(inner, str):
        fail(f"{call} put the URL straight in \"image_url\". It goes one level down: "
             "{\"type\": \"image_url\", \"image_url\": {\"url\": \"data:...\"}}.", see=SENDING)
    if not isinstance(inner, dict) or not isinstance(inner.get("url"), str):
        fail(f"{call}'s part has no \"image_url\": {{\"url\": ...}} with a text in it.", see=SENDING)
    return inner["url"]


def test_image_part_is_a_data_url():
    """image_part() turns the screenshot into a base64 data URL part"""
    a = assistant()
    shot = screenshot()
    url = url_of(run(a, "image_part", shot, task="Task 1", see=TASK1), "image_part(SCREENSHOT)")
    if url.startswith("data:image/png;base64,b'"):
        fail("The data URL has b'...' in it: base64.b64encode() gives bytes, and an f-string "
             "writes bytes as b'...'. Turn them into text first: "
             "base64.b64encode(data).decode(\"ascii\").", see=SENDING)
    if not url.startswith("data:"):
        fail(f"image_part(SCREENSHOT)'s URL starts {url[:40]!r}. Send the image itself, as a data "
             "URL: f\"data:{mime};base64,{b64}\". A file path means nothing to a model on another "
             "computer.", see=SENDING)
    if url.startswith("data:image/png,") or ";base64," not in url:
        fail(f"image_part(SCREENSHOT)'s URL starts {url[:30]!r}: it's missing \";base64\". Write "
             "f\"data:{mime};base64,{b64}\".", see=SENDING)
    expect(url.startswith("data:image/png;base64,"),
           f"image_part(SCREENSHOT)'s URL starts {url[:30]!r}, but a PNG's starts "
           "\"data:image/png;base64,\": the MIME type comes from IMAGE_TYPES, by the file's "
           "extension.", see=SENDING)
    try:
        sent = base64.b64decode(url.split(",", 1)[1], validate=True)
    except ValueError:
        fail("The text after \"base64,\" isn't valid base64. Encode the file's bytes with "
             "base64.b64encode(data).decode(\"ascii\"), and add nothing else.", see=SENDING)
    expect(sent == shot.read_bytes(),
           "The base64 in image_part(SCREENSHOT)'s URL isn't the file's bytes. Read the whole file "
           "with path.read_bytes() and encode those bytes, unchanged.", see=SENDING)
    err = raises(a, "image_part", str(shot))
    expect(err is None,
           f"image_part() given the path as a string raised {type(err).__name__}: {err}. Start "
           "with path = Path(path), so a string works too.", see=TASK1)


def test_image_part_names_the_type(tmp_path):
    """image_part() gives JPEG and WEBP files their own MIME type, whatever the extension's case"""
    a = assistant()
    cases = {"photo.jpg": (JPEG, "image/jpeg"), "photo.jpeg": (JPEG, "image/jpeg"),
             "diagram.webp": (WEBP, "image/webp"), "photo.JPG": (JPEG, "image/jpeg")}
    shutil.copy(screenshot(), tmp_path / "SHOT.PNG")
    cases["SHOT.PNG"] = (None, "image/png")
    for name, (data, mime) in cases.items():
        path = tmp_path / name
        if data is not None:
            path.write_bytes(data)
        err = raises(a, "image_part", path)
        if err is not None and name.rsplit(".", 1)[1].isupper():
            fail(f"image_part() refused {name}: {type(err).__name__}: {err}. Extensions come in "
                 "capitals too (cameras write .JPG): look the type up with "
                 "path.suffix.lower().", see=SENDING)
        if err is not None:
            fail(f"image_part() refused {name}: {type(err).__name__}: {err}. A .jpg, .jpeg or "
                 ".webp file is fine: look its type up in IMAGE_TYPES.", see=SENDING)
        url = url_of(a.image_part(path), f"image_part({name!r})")
        expect(url.startswith(f"data:{mime};base64,"),
               f"image_part({name!r})'s URL starts {url[:30]!r}, but it should start "
               f"\"data:{mime};base64,\". Take the MIME type from IMAGE_TYPES, by "
               "path.suffix.lower().", see=SENDING)


def test_image_part_checks_before_sending(tmp_path):
    """a missing file, a type the model can't read and a file too big are refused before sending"""
    a = assistant()
    gif = tmp_path / "anim.gif"
    gif.write_bytes(b"GIF89a" + bytes(64))
    with fake() as llm:
        err = raises(a, "image_part", tmp_path / "nowhere.png")
        expect(isinstance(err, FileNotFoundError),
               "image_part() on a file that doesn't exist should raise FileNotFoundError, but it "
               + ("gave back a part." if err is None else f"raised {type(err).__name__}: {err}.")
               + " Check path.is_file() first, and raise FileNotFoundError with the path in the "
               "message.", see=SENDING)
        err = raises(a, "image_part", gif)
        expect(isinstance(err, ValueError),
               "image_part() on a .gif should raise ValueError (Gemini doesn't read GIFs: only "
               "PNG, JPEG, WEBP, HEIC and HEIF), but it "
               + ("gave back a part." if err is None else f"raised {type(err).__name__}: {err}.")
               + " If IMAGE_TYPES has no type for the extension, raise ValueError.", see=SENDING)
        err = raises(a, "image_part", screenshot(), max_bytes=1000)
        expect(isinstance(err, ValueError),
               "image_part(SCREENSHOT, max_bytes=1000) should raise ValueError: the screenshot is "
               f"{screenshot().stat().st_size:,} bytes. But it "
               + ("gave back a part." if err is None else f"raised {type(err).__name__}: {err}.")
               + " Compare the file's size with the max_bytes parameter (not the constant).",
               see=SENDING)
        err = raises(a, "describe_image", gif)
        expect(err is not None,
               "describe_image() on a .gif gave back a description. It should let image_part()'s "
               "ValueError through.", see=SENDING)
        expect(not llm.model_requests,
               "describe_image() on a .gif sent a request to the model before it failed. Check the "
               "file first (image_part() does), and only then call chat(): a request with a bad "
               "image costs a call and comes back as a 400.", see=SENDING)


def test_describe_image_sends_the_image_and_the_question():
    """describe_image() sends DESCRIBE_SYSTEM, then the question and the image in one user message"""
    a = assistant()
    shot = screenshot()
    with fake() as llm:
        got = run(a, "describe_image", shot, task="Task 1", see=TASK1)
        sent = list(llm.model_requests)
        other = run(a, "describe_image", shot, "What command was run?", task="Task 1", see=TASK1)
        second = llm.model_requests[-1]
    expect(len(sent) == 1,
           f"describe_image() sent {len(sent)} requests. Describing an image is one call: one "
           "chat(messages).", see=SENDING)
    request = sent[0]
    expect(request["status"] == 200,
           f"The fake model answered describe_image()'s request with {request['status']}.",
           see=READING)
    messages = request["body"]["messages"]
    expect(len(messages) == 2,
           f"describe_image() sent {len(messages)} messages, but it should send two: the system "
           "prompt, then ONE user message whose content is a list of two parts, the question and "
           "the image.", see=SENDING)
    expect(messages[0] == {"role": "system", "content": a.DESCRIBE_SYSTEM},
           f"describe_image()'s first message is {short(messages[0])}, but it should be "
           "{\"role\": \"system\", \"content\": DESCRIBE_SYSTEM}.", see=SENDING)
    user = messages[1]
    content = user.get("content")
    expect(user.get("role") == "user" and isinstance(content, list),
           f"describe_image()'s second message is {short(user)}. It should be a user message whose "
           "\"content\" is a list of parts: [{\"type\": \"text\", \"text\": question}, "
           "image_part(path)].", see=SENDING)
    kinds = [p.get("type") for p in content]
    expect(sorted(kinds) == ["image_url", "text"],
           f"describe_image()'s user message has parts of types {kinds}, but it should have two: "
           "one \"text\" (the question) and one \"image_url\" (the image).", see=SENDING)
    text = next(p for p in content if p["type"] == "text")
    expect(text.get("text") == a.DESCRIBE_QUESTION,
           f"describe_image(path)'s text part is {short(text.get('text'))}, but it should be the "
           "question parameter, DESCRIBE_QUESTION by default.", see=SENDING)
    expect(request["images"] == [{"mime": "image/png", "bytes": shot.stat().st_size}],
           f"The fake model received the images {request['images']}, but it should receive the "
           f"screenshot: one PNG of {shot.stat().st_size} bytes.", see=SENDING)
    extra = [p["type"] for p in second["body"]["messages"][1]["content"] if p.get("type") == "text"
             and p.get("text") == "What command was run?"]
    expect(extra,
           "describe_image(path, \"What command was run?\") didn't send that question. Use the "
           "question parameter in the text part, not DESCRIBE_QUESTION itself.", see=SENDING)
    want = recorded("describe-screenshot")
    expect(got == want and other == want,
           f"describe_image() gave back {short(got)}, but the model's description was "
           f"{short(want)}. Give back what chat(messages) gives back: the reply's text.",
           see=SENDING)
