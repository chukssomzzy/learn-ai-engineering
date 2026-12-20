# Hints: Multimodal AI

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: is the fake model running?

<details><summary>Hint 1: "Connection refused" when you try your code</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-multimodal</code> in the course folder. Leave it running. The checks don't need it (they start their own), but trying your code does.</details>
<details><summary>Hint 2: "Port 8100 is already in use", or the answers are about another module</summary>A fake model is already running in another terminal. Find it and read its first line (the message names its module too). If it says <code>llm-multimodal</code>, use that one. If it names another module, its replies won't fit this lesson: click in its terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-multimodal</code> again. If you can't find it, run <code>uv run course fake-llm llm-multimodal --port 8101</code> and use <code>8101</code> in place of <code>8100</code> in <code>LLM_BASE_URL</code> in <code>work/llm-multimodal/.env</code>.</details>
<details><summary>Hint 3: "LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set"</summary>There's no <code>.env</code> in your module folder yet. In the course folder: <code>cp work/llm-multimodal/.env.example work/llm-multimodal/.env</code>.</details>
<details><summary>Hint 4: "No module named 'faster_whisper'", a model that isn't downloaded, or a warning about HF_TOKEN</summary>The speech packages aren't installed (a plain <code>uv sync</code> removes them): <code>uv run course start llm-multimodal</code> installs them again. Then <code>uv run course models</code>, while you're online, fetches Whisper and the voice. The warning about unauthenticated requests and <code>HF_TOKEN</code> is harmless: the models are public.</details>
<details><summary>Hint 5: the check says Git is tracking a .env file</summary>Run the three steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it, treat that key as leaked even if you never pushed: your earlier commit still holds it, in your Git history. Delete it on the provider's website and make a new one.</details>

## Task 1: Describe an image

<details><summary>Hint 1: the shape of the part</summary>An image part is <code>{"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}</code>: the URL is one level down, under <code>"url"</code>. The MIME type comes from <code>IMAGE_TYPES.get(path.suffix.lower())</code>.</details>
<details><summary>Hint 2: the data URL has b'...' in it</summary><code>base64.b64encode(data)</code> gives bytes. Turn them into a string first: <code>b64 = base64.b64encode(data).decode("ascii")</code>, then <code>f"data:{mime};base64,{b64}"</code>.</details>
<details><summary>Hint 3: UnicodeDecodeError</summary>An image is bytes, not text. Read it with <code>path.read_bytes()</code>, never <code>read_text()</code>.</details>
<details><summary>Hint 4: the checks before sending</summary>In order: <code>if not path.is_file(): raise FileNotFoundError(...)</code>; <code>if mime is None: raise ValueError(...)</code>; <code>if len(data) > max_bytes: raise ValueError(...)</code>. Use the <code>max_bytes</code> parameter, not <code>MAX_IMAGE_BYTES</code>.</details>
<details><summary>Hint 5: describe_image's messages</summary>Two messages: <code>{"role": "system", "content": DESCRIBE_SYSTEM}</code>, then <code>{"role": "user", "content": [{"type": "text", "text": question}, image_part(path)]}</code>. One user message holds both parts. Then <code>return chat(messages)</code>.</details>

## Task 2: Transcribe a voice question

<details><summary>Hint 1: checking it's a WAV</summary><code>try:</code>, then <code>with wave.open(str(path), "rb"):</code> and <code>pass</code> inside it. Under the <code>try</code>: <code>except (wave.Error, EOFError) as err:</code> and <code>raise ValueError(f"{path.name} isn't a WAV audio file ({err})") from None</code>. Check <code>path.is_file()</code> before that, for the FileNotFoundError.</details>
<details><summary>Hint 2: Whisper</summary><code>model = whisper_model()</code>, then <code>segments, info = model.transcribe(str(path))</code>. Don't build a <code>WhisperModel</code> in <code>transcribe</code>: <code>whisper_model()</code> loads it once and keeps it.</details>
<details><summary>Hint 3: the text, and the time</summary><code>text = "".join(segment.text for segment in segments).strip()</code>. Start the clock (<code>start = time.perf_counter()</code>) before <code>model.transcribe(...)</code> and stop it after this line: the loop over <code>segments</code> is where Whisper does its work.</details>
<details><summary>Hint 4: the dictionary</summary><code>{"text": text, "language": info.language, "probability": round(info.language_probability, 2), "seconds": round(info.duration, 2), "took": round(took, 2)}</code>.</details>
<details><summary>Hint 5: "took" is too small</summary>Stop the clock only after the line that joins the segments' text. <code>model.transcribe()</code> gives back a generator: Whisper does its work while you loop over <code>segments</code>, so a clock stopped right after <code>model.transcribe(...)</code> times only the language detection.</details>
<details><summary>Hint 6: you passed language="en", and "probability" is 1</summary>That's right: when you name the language, Whisper doesn't detect it, and <code>info.language_probability</code> is exactly <code>1</code>. The check accepts it. Without <code>language=</code>, Whisper detects it and is about 0.99 sure.</details>

## Task 3: Answer it

<details><summary>Hint 1: answer's messages</summary><code>messages = [{"role": "system", "content": ANSWER_SYSTEM}]</code>. <code>if description:</code> append <code>{"role": "user", "content": SCREENSHOT_NOTE + description}</code>. Then append <code>{"role": "user", "content": question}</code>, and <code>return chat(messages)</code>.</details>
<details><summary>Hint 2: assist</summary>Three calls, in order: <code>description = describe_image(image_path)</code>, <code>heard = transcribe(audio_path)</code>, <code>reply = answer(heard["text"], description)</code>. Pass the transcript's text, not the whole dictionary. Return <code>{"description": description, "heard": heard, "answer": reply}</code>.</details>

## Task 4: Run it on a real model

<details><summary>Hint 1: where the real settings go</summary>In the <code>.env</code> at the top of the course folder, next to <code>curriculum.toml</code>, not in <code>work/llm-multimodal/.env</code>. Check that Git ignores it before your key goes in: <code>git check-ignore -v .env</code>.</details>
<details><summary>Hint 2: a 400 or 404 that mentions images</summary>The model can't see. Use one that takes images: <code>gemini-3.5-flash-lite</code> on Gemini, a free vision model on OpenRouter, or <code>qwen3-vl:2b-instruct</code> on Ollama (<code>ollama pull qwen3-vl:2b-instruct</code>).</details>
<details><summary>Hint 3: 429, or the run stops</summary>The free tier's limit: <code>chat()</code> already waited and tried again. Wait a minute (or until tomorrow, for a daily limit), and run <code>uv run course live llm-multimodal</code> again.</details>
<details><summary>Hint 4: the check says the record isn't committed</summary><code>git add work/llm-multimodal/live_run.json</code>, then <code>git commit -m "llm-multimodal: run it on a real model"</code>. The check reads the committed file, not the one on your disk.</details>
<details><summary>Hint 5: httpx.ReadTimeout with Ollama</summary>The model didn't answer within <code>chat()</code>'s 4 minutes: its first request loads it into memory, which on a CPU can take minutes. Run <code>uv run course live llm-multimodal</code> again: Ollama keeps the model loaded for 5 minutes after its last request, so the second run answers much sooner.</details>
<details><summary>Hint 6: 401 or 403</summary>The provider refused your key. Check <code>LLM_API_KEY</code> in the <code>.env</code> at the top of the course folder: the whole key, with no quotes or spaces around it. If you made a new key, put the new one there.</details>
<details><summary>Hint 7: the check says there's no answered call with 2 (or 3) messages</summary>The record holds every call your run made, and one of the two didn't get an answer. Look at the run's output: the description call failed if the model can't read images (pick one that can, see Hint 2); the answer call is missing if Task 3 isn't finished. Fix it, run <code>uv run course live llm-multimodal</code> again, and commit the new <code>live_run.json</code>.</details>

## Task 5: Speak the answer back

<details><summary>Hint 1: the voice</summary><code>audio = load_tts().generate(clean, sid=0, speed=1.0)</code>, then <code>sherpa_onnx.write_wave(str(path), audio.samples, audio.sample_rate)</code>. Return <code>round(len(audio.samples) / audio.sample_rate, 2)</code>.</details>
<details><summary>Hint 2: words go missing</summary>The voice skips anything its dictionary lacks, like <code>`git</code> with its backtick. Clean the text first: <code>clean = re.sub(UNSPEAKABLE, " ", text)</code>, and raise <code>ValueError</code> <code>if not clean.strip()</code>.</details>
