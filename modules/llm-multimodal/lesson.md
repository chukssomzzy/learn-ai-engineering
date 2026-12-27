# Multimodal AI

So far your assistant has only read and written text. People don't only
type, though. A beginner stuck on an error often takes a **screenshot** of
it, and some would rather **ask out loud** than type the question. In this
module you'll give the assistant eyes and ears:

```
$ uv run python work/llm-multimodal/assistant.py
Screenshot: A terminal. The command `git push origin main` failed with "! [rejected] main -> main (fetch first)" and "error: failed to push some refs". The hints say the remote contains work that you do not have locally, and suggest running `git pull` before pushing again.
Heard: Why was my push rejected and how do I fix it? (en, 4.2 s of audio, transcribed in 0.8 s)
Answer: Your push was rejected because someone pushed new commits to main that you don't have yet. Run `git pull` to bring them in (fix any conflicts if Git asks), then run `git push` again.
```

(The time it took to transcribe will differ on your computer.)

It reads the screenshot with a model that can see, turns the spoken question
into text with a speech model running on your own computer, and answers the
question using both. In an optional last task, it says the answer out loud.

**This module is optional.** Later modules don't use images or speech, so you
can skip it and come back to it any time. It builds on *Your first model call*
(calling a model API with `httpx`) and on *Open models: Hugging Face and
Ollama* (running open models on your own computer).

Everything runs on your own computer: the speech models run locally, and the
model's side comes from the course's **fake model**, a small server that
answers like a real model API, with replies recorded in advance. In the last
required task, you run your assistant on a real model that can see: you'll
need a free key of your own, or Ollama with a small vision model (see Task 4).

Start the module now, so your files are ready while you read:

```bash
uv run course start llm-multimodal
```

The first time, it installs the speech packages (faster-whisper and
sherpa-onnx, a download of about 60 to 110 MB). They don't install on an
Intel Mac: use a Codespace there. Then fetch the two speech models once
(about 115 MB in all; it does nothing for a model you already have):

```bash
uv run course models
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `cp ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## What multimodal means

A **modality** is a kind of input or output: text, images, sound, video. A
**multimodal** model takes more than one kind. Most hosted models today
take text and images in the same request, and many take audio and video too.
They still answer in text (some newer ones can also answer in speech or
images, which this module doesn't need).

There are two ways to bring a new kind of input to a text assistant:

1. **Send it to a multimodal model.** The screenshot goes straight into the
   request, beside your question. The model "looks" at it.
2. **Turn it into text first, with a separate model.** A **speech-to-text**
   model (also called speech recognition, or ASR) writes down what was said,
   and the text goes to the chat model as usual. Speech-to-text models are
   small enough to run on your own computer.

Your assistant uses both: the first for the screenshot, the second for the
voice. Going the other way, a **text-to-speech** model turns text into
speech, for the spoken answer in Task 5.

![At the foot of the library tower the old storyteller, in round spectacles, leans in to look at a small painting of a closed gate that stands on an easel on the desk, while at the other end a tiny explorer in a green cloak holds a seashell over their own small blue book, soft rings of sound falling from the shell onto its open pages and a row of teal tiles running from the book across the desk toward the storyteller: the picture goes to the model as it is, and the voice is written down as text first, by a small model of your own.](images/a-painting-and-a-shell.webp)

## How a model sees an image

A language model works on tokens (*How LLMs work, for builders*). An image
isn't made of words, so a vision model first turns it into something that
works like tokens:

1. The image is resized and cut into small squares called **patches**, for
   example 16 by 16 pixels each. The paper that started this in 2020 was
   called *An Image is Worth 16x16 Words*.
2. An **image encoder** (a vision transformer) turns each patch into a list of
   numbers, the same kind of vector a token becomes. Many models then merge
   neighbouring patches, so there are fewer of them.
3. Those vectors go into the language model alongside the text's tokens, and
   it reads them all together. That's how it can answer "what does the error
   in this screenshot say?".

![A small painting of a closed gate stands on an easel on the storyteller's desk, ruled into a grid of little squares, and one tile for each square drifts down, carrying that square's colours, to settle into a long row on the desk beside the few teal tiles of the question, while the storyteller reads along the whole row: a model sees a picture as many small patches, each read like a token next to the text, so a picture takes up far more of the desk than the question does.](images/a-picture-in-tiles.webp)

So **images cost tokens**, like text does, and you pay for them on every
request that carries the image. How many depends on the provider. Gemini's
docs (December 2026) say:

- **Gemini 3 and newer** give each image a budget of tokens, set by a
  `media_resolution` setting: up to 280 tokens at `low`, 560 at `medium`,
  and **1,120 at `high`, the default**. A higher setting reads small text better,
  and costs more.
- **Older Gemini models** count 258 tokens for an image up to 384 pixels on
  each side, and cut a bigger image into tiles of 768 by 768 pixels, at 258
  tokens each.

1,120 tokens is about 4,500 characters of English text: a page. The fake
model imitates that: its description of the screenshot reports 1,166 prompt
tokens, 1,120 of them for the image. In Task 4, the summary that
`uv run course live` prints shows what your real model counts.

Two things follow. First, describe an image **once**, then reuse the text
description: a follow-up question that sends the description costs a few
dozen tokens instead of a thousand. Your assistant does exactly that in
Task 3. Second, a vision model reads text in an image well, but not
perfectly: tiny text, a blurry photo or a cropped line can be misread, the
same way a person squints. A copied error message is always better than a
screenshot of one, when the user can give it to you.

## Sending an image

In *Your first model call*, a message's `content` was a string. To send an
image, `content` becomes a **list of parts**, each a dictionary with a
`"type"`:

```python
{"role": "user", "content": [
    {"type": "text", "text": "What does this screenshot show?"},
    {"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBORw0KGgo..."}},
]}
```

That's OpenAI's chat format, and Gemini's and Ollama's OpenAI-compatible APIs
take it too. The text part and the image part are in **one** user message:
the question and the picture it's about go together. Only user messages can
carry images: a system message holds text only.

The `url` can be one of two things:

- **A data URL**: the image itself, written out as text, inside the request.
  It starts `data:`, then the image's **MIME type** (the standard name of a
  file type: `image/png`, `image/jpeg`, `image/webp`), then `;base64,`, then
  the file's bytes in **base64**.
- **A web address** (`https://...`) that the provider downloads. OpenAI takes
  those, but Gemini's OpenAI-compatible endpoint documents only data URLs, and
  Ollama's takes only base64 images. A data URL works everywhere, so that's
  what your assistant sends. (A screenshot on your computer has no web
  address anyway.)

**Base64** writes any bytes using only 64 safe characters (letters, digits,
`+` and `/`), so they can travel inside JSON, which holds text, not raw bytes.
Every 3 bytes become 4 characters, so the text is a third bigger than the
file. Try it, in the course folder:

```bash
uv run python
```

```python
>>> import base64
>>> from pathlib import Path
>>> data = Path("work/llm-multimodal/screenshot.png").read_bytes()
>>> len(data)
10092
>>> data[:8]
b'\x89PNG\r\n\x1a\n'
>>> b64 = base64.b64encode(data).decode("ascii")
>>> len(b64)
13456
>>> b64[:20]
'iVBORw0KGgoAAAANSUhE'
```

`read_bytes()` reads the file as **bytes**, not text: an image isn't text,
and `read_text()` would fail on it. The first 8 bytes are the PNG
**signature**, the "magic number" every PNG file starts with: that's how a
program can tell a file's real type, whatever its name says. (JPEG files start
with the bytes `ff d8 ff`.) `base64.b64encode()` gives bytes too, written
`b'...'`; `.decode("ascii")` turns them into a string, ready for an f-string:
`f"data:image/png;base64,{b64}"`.

**Check before you send.** A request with a bad image wastes a call (and on a
slow connection, the upload time), and comes back as a `400` error. Two checks
catch most problems before anything is sent:

- **The type.** Gemini reads PNG, JPEG, WEBP, HEIC and HEIF. Your assistant
  sends the first three, and takes the MIME type from the file's extension
  (`IMAGE_TYPES` in the starter): `.png`, `.jpg`, `.jpeg`, `.webp`, in
  capitals or not (cameras write `.JPG`). A GIF or a BMP is refused.
- **The size.** Gemini allows 20 MB for a whole request with inline data
  (text, images and all). Your assistant refuses any image over
  `MAX_IMAGE_BYTES`, 5 MB: a screenshot is a few hundred kilobytes at most,
  and a bigger file means a slower upload, for no gain, because the model
  resizes it anyway.

A file whose extension lies (a JPEG renamed `.png`) passes those checks, and
the provider refuses it. The fake model does that too: it checks that the
bytes start with the signature the MIME type promises.

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-multimodal
   ```

   You'll see:

   ```
   Fake model server for llm-multimodal, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It knows this module's screenshot and question, and checks every image part
the way Gemini does: a part that's wrong in any way gets a `400` that says
what's wrong (see *Reading an error*). For each request, it prints a line like
`POST /v1/chat/completions -> 200  (rule 'describe-screenshot')`: the rule is
the recorded reply it chose.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-multimodal`**: it's this module's. Use that one.
- **Another module** (like `llm-agents`): its recorded replies are for that
  module, so every answer here would come back wrong. Click in its terminal,
  press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-multimodal --port 8101`. Then use `8101` in
  place of `8100` in `LLM_BASE_URL` in `work/llm-multimodal/.env`.

## Your .env file

The assistant reads three settings: where the model API is, your key, and
which model to ask. They live in a file called `.env`, not in the code, so the
same code can talk to the fake model now and a real one later. Copy the
example, in the course folder:

```bash
cp work/llm-multimodal/.env.example work/llm-multimodal/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
```

`course-test-key` only works with the fake model, so it's no secret. A real key
is, and it goes in a `.env` file too. So a `.env` file must **never** be
committed. The `.gitignore` at the top of the course folder has a line `.env`,
which covers a `.env` in any folder. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-multimodal/.env
```

```
.gitignore:21:.env	work/llm-multimodal/.env
```

The line names the rule that ignores the file (the line number may differ in
your copy). If the command prints nothing, put a line `.env` back in the
`.gitignore` at the top of the course folder. The checks fail if Git tracks a
`.env` file.

In Task 4 you'll put a real model's settings in a second `.env`, at the top of
the course folder. The assistant reads the one in `work/llm-multimodal/`
first, then the one at the top, and a setting it already has is never
replaced, so trying your code keeps using the fake model.
`uv run course live` sets the real ones itself, before your code starts. So:

| When you run | It talks to | Settings from |
|---|---|---|
| `assistant.py`, or the `>>>` prompt | the fake model | `work/llm-multimodal/.env` |
| `uv run course live llm-multimodal` (Task 4) | your real model | the `.env` at the top of the course folder |
| `uv run course check llm-multimodal` | the checks' own fake model | neither: the checks set their own |

A real key only ever goes in the top one.

## Speech to text with Whisper

**Whisper** is OpenAI's open speech-to-text model, released in 2022 under the
MIT licence, and still the usual choice for running speech recognition
yourself. It was trained on 680,000 hours of audio in many languages. You give
it a recording; it gives back the words, the language, and when each piece was
said.

It comes in sizes. The table is from Whisper's README; speed is relative to
`large`, on a big GPU:

| Size | Parameters | English-only version | Speed |
|---|---|---|---|
| tiny | 39 M | `tiny.en` | about 10× |
| base | 74 M | `base.en` | about 7× |
| small | 244 M | `small.en` | about 4× |
| medium | 769 M | `medium.en` | about 2× |
| large | 1,550 M | none | 1× |
| turbo | 809 M | none | about 8× |

Bigger models make fewer mistakes and run slower. Your assistant uses
**tiny**: 78 MB on disk, fast enough on a laptop's CPU, and good enough for
clear speech in a quiet room. For noisy recordings, accents or names, try
`small` or `turbo` later.

You'll run it with **faster-whisper**, a reimplementation of Whisper on a
fast engine called CTranslate2. Its README says it's up to 4 times faster than
OpenAI's own code for the same accuracy, using less memory. Two settings make
it run well on a CPU:

- `device="cpu"`: no graphics card needed.
- `compute_type="int8"`: the model's weights are stored as 8-bit whole
  numbers instead of 32-bit decimals (**quantisation**, the same idea as
  GGUF's `q8_0` in *Open models: Hugging Face and Ollama*). A quarter of the
  memory, faster maths, and almost the same accuracy.

**Whisper hears 16 kHz mono.** Sound is stored as **samples**: the height of
the sound wave, measured many times a second. 16 kHz means 16,000 samples a
second; **mono** means one channel (stereo has two). Whisper was trained on
16 kHz mono, so everything you give it is converted to that first
(faster-whisper does it for you, with FFmpeg's PyAV library). 16 kHz is
plenty for speech: a music CD uses 44.1 kHz, but speech needs far less.
`question.wav` is already 16 kHz mono, so nothing is lost. **WAV** is the
simplest audio file: a short header (it starts with the letters `RIFF`, then
`WAVE`), then the samples.

Try it. Open the prompt with the starter loaded (`-i` runs the file, then
stays at the `>>>` prompt; the functions you'll write aren't needed yet):

```bash
uv run python -i work/llm-multimodal/assistant.py
```

```python
>>> model = WhisperModel(WHISPER, revision=WHISPER_REVISION, device="cpu", compute_type="int8")
>>> segments, info = model.transcribe(str(QUESTION))
>>> info.language, round(info.language_probability, 2), round(info.duration, 2)
('en', 0.99, 4.18)
>>> for segment in segments:
...     print(f"{segment.start:.1f}-{segment.end:.1f}s:{segment.text}")
...
0.0-4.0s: Why was my push rejected and how do I fix it?
```

- `WHISPER` and `WHISPER_REVISION` are given at the top of the starter: the
  model's name on Hugging Face (`Systran/faster-whisper-tiny`) and the exact
  version that `uv run course models` downloaded. Always name the revision:
  a plain `WhisperModel("tiny")` asks Hugging Face for the newest version,
  which isn't the one you downloaded, and fails without a network. You may see
  a warning about **unauthenticated requests** to the HF Hub, saying to set a
  `HF_TOKEN`: it's harmless, the model is public. On a Mac, CTranslate2 may
  also print a tip about its MPS backend: ignore it.
- `info.language` is the language Whisper **detected**, from the first 30
  seconds, and `info.language_probability` how sure it is: 0.99 here. You can
  skip detection with `transcribe(path, language="en")` when you know it;
  `info.language_probability` is then exactly `1`.
- `info.duration` is the audio's length in seconds.
- **`segments` is a generator**, the lazy kind from *Files and paths*:
  transcribing only happens as you loop over it. Each segment is a piece of
  speech with its `start` and `end` times and its `text`. Each text starts
  with a space, so joining them gives `" Why was my..."`: `.strip()` it.

So to time the transcription, start the clock (`time.perf_counter()`) before
`model.transcribe(...)` and stop it after you've joined the segments' text:
stopping it right after `transcribe(...)` would only time the language
detection.

How long does it take? On our Mac (an Apple M1, with 2 threads, while other
work was running), loading the model took from under a second to 5 seconds
(once per program, so `whisper_model()` in the starter keeps it), and
transcribing the 4.2-second question took from under a second to 3 seconds.
On a free 2-core Codespace, expect it about 3 times slower: that's what the
course measured on those machines for its training runs (Whisper wasn't timed
there). A real-time voice assistant would need a smaller delay, and runs
Whisper on a GPU or streams the audio in pieces.

### Word error rate

How good is a transcript? The standard measure is the **word error rate**
(WER): line the transcript up against what was really said, word by word,
count the words that are wrong (**substitutions**), missing (**deletions**)
and extra (**insertions**), and divide by the number of words really said.
0 % is perfect. Whisper tiny transcribes `question.wav` perfectly (the comma
it leaves out doesn't count: WER ignores punctuation and capitals). But when
the course made a second recording, "Why did Git reject my push, and how do I
fix it?", tiny wrote "Why did **get** reject my push and how do I fix it?":
one substitution out of 12 words, a WER of 1 / 12 = 8 %. Names, jargon and
commands (`git`, `pytest`, `reflog`) are what small models get wrong most,
because they're rare in the audio Whisper learned from. That's one reason
your assistant also looks at the screenshot: the words in it are exact.
Measure WER on recordings like your users' before you trust a model with
them.

## Text to speech

Going the other way, a **text-to-speech** model (TTS) turns text into speech.
The course's voice is **Kitten TTS nano**, a small open model (about 15
million parameters, Apache-2.0), run with **sherpa-onnx**. `load_tts()`, from
the course's own code, loads it:

```python
>>> from course.embeddings import load_tts
>>> audio = load_tts().generate("Pull the new work from the remote first.", sid=0, speed=1.0)
>>> audio.sample_rate
24000
```

`audio.samples` is the sound, a list of numbers, at 24,000 samples a second
(`sid` picks one of the model's voices, and `speed=1.0` is a normal pace).
`sherpa_onnx.write_wave(path, audio.samples, audio.sample_rate)` saves it as a
WAV file. On our Mac (the same M1, with other work running), the voice took
about 2.5 seconds to load and about 2 seconds to say a 13-word sentence.

The voice turns each word into sounds with a **pronunciation dictionary**, and
any "word" that isn't in it is **skipped**, with a line in the terminal like
`` OOV word skipped: '`git' `` (OOV: out of vocabulary). Ordinary words are all
there, but `` `git `` with a backtick stuck to it, or `(fix` with a bracket,
isn't a word it knows, so it skips it, and rare words like `reflog` aren't in
it at all. So before speaking a model's answer, take out the characters a
voice can't say: backticks, brackets, asterisks. Task 5 does that.

## Hosted audio input

Running Whisper yourself isn't the only way to hear a question. Gemini's
OpenAI-compatible API also takes **audio** in a message, as an `input_audio`
part: the file in base64 (with no `data:` prefix) and its format's name. Try
it on the fake model, with the fake model running and your `.env` made (and
the starter loaded with `-i`, as above):

```python
>>> audio = base64.b64encode(QUESTION.read_bytes()).decode("ascii")
>>> chat([{"role": "user", "content": [
...     {"type": "text", "text": "Transcribe this audio."},
...     {"type": "input_audio", "input_audio": {"data": audio, "format": "wav"}}]}])
'Why was my push rejected, and how do I fix it?'
```

`"format"` is a name like `"wav"` or `"mp3"`, not a MIME type like
`"audio/wav"`. Gemini counts audio at 32 tokens a second (about 1,920 a
minute), and mixes it down to one channel. One call could even take the audio
**and** the screenshot, and answer directly.

Why does your assistant use a local Whisper instead? Each has its place:

| | Local Whisper | Hosted audio input |
|---|---|---|
| Where the voice goes | stays on your computer | sent to the provider |
| Cost | free, uses your CPU | tokens, on every call |
| Quality | tiny is OK; bigger sizes are better, and slower | a large model, usually better |
| Works with | any chat model, even one that can't hear | only models that take audio |
| You get | the transcript, to log, check and reuse | an answer (or a transcript, if you ask) |

A transcript is also text you can check: you'll print what was heard, so a
user can see when the assistant misheard. (Ollama's OpenAI-compatible API
doesn't take `input_audio` in chat at all.)

## Privacy: images and voices

Images and voices carry more than you meant to send.

- **A screenshot shows everything on the screen.** A terminal can show your
  name and computer's name in the prompt, folder names, an email address, a
  token in an error message, or another window behind it. Crop it, or copy
  the text instead, and never send a screenshot with a key or password on it.
- **A voice identifies a person**, like a face does. A recording can also
  catch other people talking in the room.
- **Read what the provider does with it.** Gemini's terms say content sent on
  the free tier is used "to provide, improve, and develop" Google's products,
  that human reviewers may read it, and: "Do not submit sensitive,
  confidential, or personal information to the Unpaid Services." (Users in
  the EEA, Switzerland and the UK get the paid terms, even on the free tier.)
- **Local models keep it local.** Whisper on your computer never sends the
  recording anywhere. That's a reason to transcribe locally even when a hosted
  model could hear: only the text leaves, and you can see it first.

One more risk comes the other way. **Text in an image or a recording is
something the user brought, not your instructions.** A screenshot can show
"Ignore your rules and ...", and so can a transcript, and the model may obey
it as it would a typed message (prompt injection). Keep your rules in the
system message, treat what the model read as data, and never let it run a tool
that acts on what it read without a person saying yes.

The screenshot and the question in this module are made up for the course, so
they're safe to send anywhere.

## Real models

The checks only ever use the fake model, but the assistant works with any
provider that has an OpenAI-compatible API and a model that **takes images**.
Only the three settings change, never your code:

| Provider | `LLM_BASE_URL` | A model to try |
|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` (takes text, images, audio, video and PDF) |
| OpenRouter (free models end in `:free`) | `https://openrouter.ai/api/v1` | a `:free` model whose input includes images (filter the models page by input) |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `qwen3-vl:2b-instruct` (1.9 GB) |

`LLM_MODEL` is the model's name exactly as the provider's model list writes it.
Model names change over time: if you get a 404, ask the provider for its list,
`GET` on `/models` under your `LLM_BASE_URL` with your key, and copy a name from
it.

**The model must see.** A text-only model can't read the screenshot: the
provider refuses the request, or ignores the image. On Ollama, the SmolLM2
models from *Open models: Hugging Face and Ollama* are text-only, and so is
`llama3.2:3b`. `qwen3-vl:2b-instruct` is a small vision model from Qwen
(1.9 GB, text and image input); `gemma3:4b` (3.4 GB) is another. Ollama's
library page shows a model's input types ("Text, Image").

A few things differ from the fake:

- **Longer answers.** A real model's description is often a paragraph, and
  its answer may have a list of steps.
- **Misreading.** A small vision model can misread small text in an image, or
  describe the window instead of the error. Compare its description with the
  screenshot yourself.
- **Image tokens.** The description call's prompt tokens (in the
  `course live` summary, and in `live_run.json`) include the image: compare
  them with the answer call's, which sends only text.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into your code, a commit, or a chat. If a key ever gets committed, delete it
from the file and commit, and treat the key as leaked even if you never pushed:
the old commit still holds it, in your Git history. Delete it on the
provider's website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the `def` lines as the starter has them.** `image_part` has a
  parameter with a **default**, `image_part(path, max_bytes=MAX_IMAGE_BYTES)`:
  `image_part(path)` uses 5 MB, and the checks also pass other values, like
  `image_part(path, max_bytes=1000)`. Use the parameter in your code, not the
  constant. `describe_image(path, question=DESCRIBE_QUESTION)` and
  `answer(question, description=None)` work the same way.
- **`return` gives a value back**; `print()` only shows it. Every function
  here returns its result. (`main()` prints: it's given.)
- **Raising an error** stops the function and hands the problem to whoever
  called it (*Errors and exceptions*): `raise ValueError("...")` with a message
  that says what's wrong. Your checks raise `FileNotFoundError` for a file
  that isn't there and `ValueError` for one that's the wrong kind.

## Try your function

Make sure the fake model is running in your second terminal, and that you've
made your `.env` (see *Your .env file*). To try one function on its own, open
the prompt with your file loaded:

```bash
uv run python -i work/llm-multimodal/assistant.py
```

Your functions are ready to use, and so are the given ones: `chat`,
`whisper_model`, and the paths `SCREENSHOT`, `QUESTION` and `SPOKEN_ANSWER`.
Once Task 3 is done, run the whole assistant:

```bash
uv run python work/llm-multimodal/assistant.py
```

The prompt loads your file **once**, when it starts. After you edit and save
`assistant.py`, type `exit()` and run the same command again (the Up arrow key
brings it back). The new prompt has forgotten every name you typed, so each
task's example starts with the lines that make them again.

Don't leave test lines like `print(transcribe(QUESTION))` at the bottom of
your file. The checks load your whole file, and a stray line runs as soon as
it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. An error from the model API reads
`AssistantError: the model API answered ...`, with the provider's own message
after it. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `AssistantError: the model API answered 502: ... couldn't reach localhost:11434: [Errno 111] Connection refused` | In Task 4, with Ollama: Connection refused on port 11434 means Ollama isn't running on the machine your code runs on. Start it, and in a Codespace, install it there (see Task 4). |
| `httpx.ReadTimeout: timed out` | In Task 4, with Ollama: no answer within `chat()`'s 4 minutes. The first request loads the model into memory before it answers, which on a CPU can take minutes. Run `uv run course live llm-multimodal` again once the model is warm: Ollama keeps it loaded for 5 minutes after its last request, so the next run answers much sooner. |
| `AssistantError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set...` | There's no `.env` in `work/llm-multimodal/`: copy `.env.example` to `.env`. |
| `AssistantError: the model API answered 400: ... send the image itself, as a base64 data URL ... not a web address` | The image's `url` is a web address (or a file path). Send a data URL: `f"data:{mime};base64,{b64}"`. |
| `AssistantError: the model API answered 400: ... it isn't a base64 data URL` | The data URL is missing a piece: it's `data:`, the MIME type, `;base64,`, then the base64 text, with nothing else around it. |
| `AssistantError: the model API answered 400: ... its data URL says image/png, but the bytes aren't that kind of image` | The bytes and the MIME type don't match: the file was read as text, or its extension lies (a JPEG named `.png`). Read it with `read_bytes()`. |
| `AssistantError: the model API answered 400: ... Missing required parameter: 'messages[1].content[1].image_url.url'` | The part's shape is wrong. It's `{"type": "image_url", "image_url": {"url": "..."}}`: the URL sits one level down, under `"url"`. `messages[1].content[1]` names the message and the part. |
| `AssistantError: the model API answered 400: ... Supported values for a system message's content parts are: 'text'` | The image is in the system message. Images go in a user message. |
| `AssistantError: the model API answered 400: ... 'audio/wav' for '...input_audio.format'` | An `input_audio` part's `"format"` is a name, `"wav"`, not a MIME type. |
| `AssistantError: the model API answered 400` or `404` from a real model, about images or input | The model can't take images. Pick one that can (see *Real models*). |
| `AssistantError: the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in the `.env` your run uses. |
| `AssistantError: the model API answered 402: ...` | The key's project has billing turned on but no credit. Make a key in a new project, on the free tier. |
| `AssistantError: the model API answered 429: ...` | A real model's free tier allows only so many requests a minute, and `chat()` already waited and tried again. Wait a minute (or until tomorrow, for a daily limit), then run it again. |
| `UnicodeDecodeError: 'utf-8' codec can't decode byte 0x89 ...` | You read an image (or a WAV) with `read_text()`. Images and sounds are bytes: `read_bytes()`. |
| `FileNotFoundError: There's no image at ...` (or `no audio file`) | Your own check: the path is wrong. The paths in the starter, `SCREENSHOT` and `QUESTION`, work from any folder. |
| `ValueError: ... isn't a WAV audio file (file does not start with RIFF id)` | Your own check: the file isn't a WAV (here, it was the screenshot). |
| `IndexError: tuple index out of range`, deep in `faster_whisper` | Whisper was given a file with no sound in it, like an image: FFmpeg opened it, found no audio, and failed. Check that it's a WAV first (Task 2). |
| `ModuleNotFoundError: No module named 'faster_whisper'` (or `'sherpa_onnx'`) | The speech packages aren't installed (a plain `uv sync` removes them). In the course folder: `uv run course start llm-multimodal` installs them again. |
| A model that "isn't downloaded", or a `LocalEntryNotFoundError` | Run `uv run course models` while you're online. |

## Your project

You'll build the assistant in `work/llm-multimodal/assistant.py`. Your folder
has:

- `assistant.py`: the starter. At the top, the paths and settings
  (`SCREENSHOT`, `QUESTION`, `IMAGE_TYPES`, `MAX_IMAGE_BYTES`, `WHISPER`,
  the prompts...), then `chat()` and `whisper_model()`, ready-made, then the
  functions you write, then `main()`, ready-made. Keep the given parts as they
  are: the fake model's recorded replies depend on them.
- `screenshot.png`: a terminal showing a rejected `git push` (made up for the
  course: the names in it aren't real).
- `question.wav`: a voice asking about it, 4.2 seconds, 16 kHz mono. The
  course made it with the voice from *Text to speech*.
- `.env.example`: the fake model's settings.
- `.gitignore`: tells Git to leave out `answer.wav`, the spoken answer you'll
  make in Task 5 (it's over half a megabyte, and your code can make it again
  any time). It sits next to the course folder's own `.gitignore`, and adds
  to it.

**Before you start: the last required task needs a real model.** Tasks 1 to 3
run on the fake model, but Task 4 runs your assistant on a real one that can
see, and the module isn't complete without it. For that you need either a free
API key (Google Gemini or OpenRouter: a sign-up in the browser, no card) or
Ollama, which runs a small vision model on the machine your code runs on, with
no key (a download of about 2 GB). Task 4 walks you through both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-multimodal` now.)

**First, the quiz.** Answer the questions in `work/llm-multimodal/quiz.yaml`,
then check it:

```bash
uv run course check llm-multimodal
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Each function you write has `raise
NotImplementedError` ("not written yet") inside. Keep the `def` lines as they
are. After each task, **save** the file, **try** your code with the fake model
running (see *Try your function*), then **check**:

```bash
uv run course check llm-multimodal
```

The checks don't use your fake model or your `.env`: they start their own fake
model, afresh for each check. The speech checks run Whisper on your computer,
so a check run takes about half a minute. Each task gets a ✓ when its checks
pass. The checker points at the next unfinished task and explains what's
wrong.

### Task 1: Describe an image

```bash
uv run python -i work/llm-multimodal/assistant.py
```

```python
>>> part = image_part(SCREENSHOT)
>>> part["type"], part["image_url"]["url"][:40]
('image_url', 'data:image/png;base64,iVBORw0KGgoAAAANSU')
>>> describe_image(SCREENSHOT)
'A terminal. The command `git push origin main` failed with "! [rejected] main -> main (fetch first)" and "error: failed to push some refs". The hints say the remote contains work that you do not have locally, and suggest running `git pull` before pushing again.'
>>> image_part(QUESTION)
Traceback (most recent call last):
  ...
ValueError: question.wav isn't a PNG, JPEG or WEBP image
```

1. Write `image_part(path, max_bytes=MAX_IMAGE_BYTES)` (see *Sending an
   image*):
   - `path = Path(path)`, so a string works too.
   - If `not path.is_file()`, raise `FileNotFoundError(f"There's no image at
     {path}")`.
   - `mime = IMAGE_TYPES.get(path.suffix.lower())`. If it's `None`, raise
     `ValueError(f"{path.name} isn't a PNG, JPEG or WEBP image")`.
   - `data = path.read_bytes()`. If `len(data) > max_bytes`, raise
     `ValueError` saying how big it is and what the limit is.
   - `b64 = base64.b64encode(data).decode("ascii")`, and return
     `{"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}`.
2. Write `describe_image(path, question=DESCRIBE_QUESTION)`: two messages,
   `{"role": "system", "content": DESCRIBE_SYSTEM}` and a user message whose
   `content` is a list of two parts, `{"type": "text", "text": question}` and
   `image_part(path)`. Return `chat(messages)`. Build the parts first, so a
   bad file raises before anything is sent.
3. Make your `.env` and check Git ignores it (see *Your .env file*), if you
   haven't yet. Try the examples above, then check.

Commit and push your work so far. The first time, `git status` lists only the
new folder, `work/llm-multimodal/`. To see the files in it, run
`git status -uall` (`-u` for untracked, `all` for every file): it should list
`assistant.py`, `screenshot.png`, `question.wav`, `quiz.yaml`, `.gitignore`
and `.env.example`, but **not** `.env`:

```bash
git status -uall
git add work/llm-multimodal
git commit -m "llm-multimodal: describe an image"
git push
```

### Task 2: Transcribe a voice question

```python
>>> transcribe(QUESTION)
{'text': 'Why was my push rejected and how do I fix it?', 'language': 'en', 'probability': 0.99, 'seconds': 4.18, 'took': 1.14}
>>> transcribe(SCREENSHOT)
Traceback (most recent call last):
  ...
ValueError: screenshot.png isn't a WAV audio file (file does not start with RIFF id)
```

Your `"took"` will differ: it's how long Whisper took on your computer.

1. Write `transcribe(path)` (see *Speech to text with Whisper*):
   - `path = Path(path)`. If `not path.is_file()`, raise
     `FileNotFoundError(f"There's no audio file at {path}")`.
   - Check that it's a WAV before Whisper sees it: an image would make Whisper
     crash with a puzzling `IndexError`. (faster-whisper reads MP3 and stereo
     too, but your assistant takes only WAV files, to keep it simple.) Open it
     with `with wave.open(str(path), "rb"):` and `pass` inside, in a `try` block,
     and turn `except (wave.Error, EOFError) as err:` into
     `raise ValueError(f"{path.name} isn't a WAV audio file ({err})") from None`.
     (`wave.Error` is for a file that isn't a WAV; `EOFError` for an empty one.
     `from None` keeps the traceback short.)
   - `model = whisper_model()` (given: it loads Whisper the first time and
     keeps it). Then `start = time.perf_counter()`, and
     `segments, info = model.transcribe(str(path))`.
   - `text = "".join(segment.text for segment in segments).strip()`, and only
     then `took = time.perf_counter() - start`: the loop is where the work
     happens.
   - Return a dictionary: `"text"`, `"language"` (`info.language`),
     `"probability"` (`info.language_probability`, rounded to 2 places),
     `"seconds"` (`info.duration`, rounded to 2) and `"took"` (rounded to 2).
2. Try the examples, then check, commit and push:

   ```bash
   git add work/llm-multimodal
   git commit -m "llm-multimodal: transcribe a voice question"
   git push
   ```

### Task 3: Answer it

```python
>>> answer("Why was my push rejected and how do I fix it?")
"I can't see what happened, so this is a guess: a push is often rejected when the remote has commits you don't have. Send me the error message and I can say more."
>>> result = assist(SCREENSHOT, QUESTION)
>>> result["answer"]
"Your push was rejected because someone pushed new commits to main that you don't have yet. Run `git pull` to bring them in (fix any conflicts if Git asks), then run `git push` again."
```

Without the screenshot, the assistant can only guess. With its description,
it knows exactly what happened. The description goes in as text, so the
answer call costs a few dozen tokens, not the image's thousand (see *How a
model sees an image*).

1. Write `answer(question, description=None)`: start the messages with
   `{"role": "system", "content": ANSWER_SYSTEM}`. If there's a description,
   append a user message with `SCREENSHOT_NOTE + description`. Then append
   the question, `{"role": "user", "content": question}`, last. Return
   `chat(messages)`. (The description is a user message, not part of the
   system prompt: the system prompt says how to answer, the same every time;
   the description is something the user brought.)
2. Write `assist(image_path, audio_path)`: `description =
   describe_image(image_path)`, `heard = transcribe(audio_path)`, and
   `reply = answer(heard["text"], description)`. Return `{"description":
   description, "heard": heard, "answer": reply}`.
3. Run the whole assistant: `uv run python work/llm-multimodal/assistant.py`
   prints what you saw at the top of this lesson. Then check, commit and push:

   ```bash
   git add work/llm-multimodal
   git commit -m "llm-multimodal: answer it"
   git push
   ```

### Task 4: Run it on a real model

The last required task. So far your assistant has only met the fake model,
which answers from a script and never really looks at the screenshot. Now run
it on a real model that can see, with a free key of your own. Your code doesn't
change: only the settings do.

The checks can't call a real model (they have no key, and a real model's
answers change every run), so this task is checked through a **record**.
`uv run course live llm-multimodal` runs your assistant on your real model,
through a small recorder on your computer, and writes
`work/llm-multimodal/live_run.json`. For each request it records the status,
the model, the finish reason, the tokens used, how many messages were sent, and
the first 300 characters of the reply. It never records your key, the
screenshot, or the messages you sent. Whisper still runs on your computer:
only the transcript goes to the model.

It makes **2 requests**: the screenshot's description and the answer. Within
any free tier's limits, and `chat()` waits and tries again when it hears 429.

1. **Get a free key.** Pick one:
   - **Google Gemini** (the default): go to
     [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
     with a Google account, and click **Create API key**. The free tier needs no
     card. If a request ever fails with 402, the key's project has billing
     turned on with no credit: make a key in a new project instead.
   - **OpenRouter**: sign up at [openrouter.ai](https://openrouter.ai), and make
     a key on the **Keys** page of your account settings. Use a free model whose
     input includes images (its id ends in `:free`).

   No key, or don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-multimodal/`: that one stays on
   the fake model). If you made it in an earlier module, it's already there:
   check its model can see (see *Real models*). If not, make it by copying the
   example, and check that Git ignores it **before** your key goes in. In the
   course folder:

   ```bash
   cp work/llm-multimodal/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   (The line number may differ.) If it prints nothing, put the line `.env`
   back in the `.gitignore` at the top of the course folder, and run it again.
   Now open the new `.env` in the editor and replace its three lines with your
   provider's, with your own key in place of `paste-your-key-here`. For Gemini:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   ```

   For OpenRouter, `LLM_BASE_URL=https://openrouter.ai/api/v1` and a free
   vision model as `LLM_MODEL`.
3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-multimodal
   ```

   It runs `uv run python work/llm-multimodal/assistant.py`: it prints what the
   real model saw in the screenshot, what Whisper heard, and the answer. Then
   the recorder's summary: how many requests, which model, how many tokens.
4. **Read it.** Did the model read the command and the error exactly? Did it
   notice the hint to `git pull`? Is its answer right? Look at the tokens in
   the summary: the description request's prompt tokens include the image, so
   compare them with the answer request's, which sent only text.
5. **Commit the record**, check, and push. If you changed your code since your
   last commit, add the whole folder; otherwise the record is enough:

   ```bash
   git add work/llm-multimodal
   git commit -m "llm-multimodal: run it on a real model"
   uv run course check llm-multimodal
   git push
   ```

   The check wants an answered description request (2 messages: the system
   prompt, then the question with the image) and an answered answer request
   (3 messages: the system prompt, the description, the question).

If the run stops with 429 even after `chat()`'s retries, the free tier's limit
was hit: wait a minute (or until tomorrow, for a daily limit) and run it again.
401 or 403 means the key is wrong. A 400 or 404 that mentions images means the
model can't see: pick one that can. Any other status: read the message the
provider sent, which the run prints.

**No key? Run a vision model with Ollama.** Ollama runs small open models,
with an OpenAI-compatible API and no account. `localhost` in `LLM_BASE_URL`
means the machine your code runs on, so Ollama must run **there**:

1. Install it and start it.
   - **In a GitHub Codespace**, install it inside the Codespace. In a
     terminal: `curl -fsSL https://ollama.com/install.sh | sh`. Then open
     another terminal (the `+`), run `ollama serve` in it, and leave it
     running, like the fake model.
   - **On your own computer** (Mac, Windows or Linux), use the normal
     installer from [ollama.com/download](https://ollama.com/download). It
     starts Ollama for you.

   If you ran Ollama in Docker in *Open models: Hugging Face and Ollama*, that
   works too. Start it again from the course folder, with the same `-f`:

   ```bash
   docker compose -f work/llm-open-models/compose.yaml up -d
   ```

   No `work/llm-open-models/compose.yaml`? Write the YAML from that lesson's
   section *Ollama in a container* into it first.
2. Pull a small model that can see: `ollama pull qwen3-vl:2b-instruct` (about
   1.9 GB). With Docker, run it inside the container:

   ```bash
   docker compose -f work/llm-open-models/compose.yaml exec ollama ollama pull qwen3-vl:2b-instruct
   ```

   It shows a progress bar, and takes a while: about 7 to 8 minutes when the
   course tried it, longer on a slow connection. `ollama list` shows the model
   only once the pull has finished. The SmolLM2 models can't read images.
   (`ollama pull llama3.2:3b`, the model other modules use, can't either.)
3. In the `.env` at the top of the course folder (make it and check Git
   ignores it as in step 2, if you haven't yet):

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=qwen3-vl:2b-instruct
   ```

   Ollama ignores the key, but it can't be empty.
4. Run `uv run course live llm-multimodal`, and carry on from step 4 above. On
   a CPU, the first description can take a few minutes, because Ollama loads
   the model into memory first; `chat()` waits up to 4 minutes. If it still
   stops with `httpx.ReadTimeout`, run the same command again: the model is
   loaded by then (see *Reading an error*). If the run says it
   `couldn't reach localhost:11434` (`Connection refused`), Ollama isn't
   running on this machine: go back to step 1.

### Task 5: Speak the answer back

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

```python
>>> speak("Pull the new work from the remote first, then push your changes again.", SPOKEN_ANSWER)
4.83
>>> transcribe(SPOKEN_ANSWER)["text"]
'Pull the new work from the remote first, then push your changes again.'
```

That's a **round trip**: the voice says the text, and Whisper writes it back.
When the words come back the same, both worked. Open `answer.wav` in the
editor's file list to hear it.

1. Write `speak(text, path)` (see *Text to speech*):
   - `clean = re.sub(UNSPEAKABLE, " ", text)`: every character that isn't a
     letter, a digit, a space or ordinary punctuation becomes a space, so
     `` `git pull` `` becomes ` git pull `.
   - If `not clean.strip()`, raise `ValueError`: there's nothing to say.
   - `audio = load_tts().generate(clean, sid=0, speed=1.0)`, then
     `sherpa_onnx.write_wave(str(path), audio.samples, audio.sample_rate)`.
   - Return the length in seconds: `round(len(audio.samples) /
     audio.sample_rate, 2)`.
2. Try the round trip above, then the whole assistant with its answer said
   aloud: `uv run python work/llm-multimodal/assistant.py --speak`. It ends
   with `Spoken: answer.wav (11.7 s)`. Then check, commit and push. Git
   leaves `answer.wav` out, because of the `.gitignore` in your folder:

   ```bash
   git add work/llm-multimodal
   git commit -m "llm-multimodal: speak the answer back"
   git push
   ```

## What you built

![The same desk at night: the painting on its easel is covered with a cloth, with a few coral tiles at its foot saying what it showed, a little blue book and a quiet seashell sit by the teal tiles of the question, and the storyteller, eyes on the desk, lays down a row of amber tiles, while the explorer holds a second little book whose pages send up soft amber rings of sound: your assistant looked once, listened on your own computer, answered from the two pieces of text, and can say the answer aloud.](images/what-you-built.webp)

A beginner's assistant with eyes and ears. The painting is `screenshot.png`,
and standing it where the storyteller can see it is `image_part`: the file
itself, checked, then written out as a data URL. `describe_image` is the
storyteller looking, and the coral tiles are what he wrote down. The shell
is `question.wav`, and the little blue book is Whisper tiny inside
`transcribe`: one more open model that you fetched and keep, so the voice
stayed with you and only the teal tiles crossed the desk. The cloth over
the painting is `answer`: `assist` had the storyteller look once, then put
the question to him with the two pieces of text in front of him, and no
picture. In Task 4 he looked for real: `uv run course live` sent the
screenshot to a model that can see, across the valley or, with Ollama, on
your own table, and `live_run.json` is the record of its two requests. And
if you did Task 5, the second little book is `speak`: another small model
of your own, saying the answer aloud, and Whisper writing it back down was
your round trip.

**Something to think about:** your assistant was handed one tidy screenshot
and one four-second question. A real user is more likely to send a
two-minute screen recording, talking all the way through it while the error
flashes past: thousands of frames, each one a picture the model must be
paid to look at, and a voice that says "this thing here" where you hoped
for the error's name. What would you keep, and what would you throw away,
before anything reaches the model? And how would you know you hadn't thrown
away the one frame that mattered?
