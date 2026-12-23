"""llm-multimodal: the module's checks, driven through the CLI, and the lesson's examples.

Each mistake variant keeps every other part right (via llm_multimodal.write), so the check for the
mistaken task is the one that fails and explains itself. Speech runs on the real local models
(Whisper tiny with int8 weights, and the Kitten voice), so transcripts are compared word by word,
never as exact strings: int8 maths can differ a little between CPUs.
"""

import ast
import base64
import json
import os
import re
import subprocess
import sys
import wave

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_multimodal as sol

from course.fake_llm import load_script

SLUG = "llm-multimodal"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"
TASK_TITLES = ["Describe an image", "Transcribe a voice question", "Answer it",
               "Run it on a real model"]


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


def words(text):
    return re.findall(r"[a-z0-9']+", text.lower())


@pytest.fixture(scope="module")
def checks():
    return load_checks(MODULE)


# ---------------------------------------------------------------------------------------------
# Structure


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 5
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = sorted(f.name for f in files if "OPTIONAL = True" in f.read_text())
    assert optional == ["test_task5_speak_the_answer_back.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    assert set(sol.STUBS) == set(sol.CODE)
    for name in sol.CODE:
        assert sol.STARTER.count(sol.STUBS[name]) == 1, name
    assert "\n    raise NotImplementedError\n" not in sol.SOLUTION
    compile(sol.SOLUTION, "solution", "exec")
    assert "seed" not in sol.STARTER


def test_starter_pins_the_course_models():
    """The starter's Whisper is the one `course models` caches (docs/AUTHORING.md, 40-44)."""
    from course import embeddings
    tree = ast.parse(sol.STARTER)
    values = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
              if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
              and n.targets[0].id in ("WHISPER", "WHISPER_REVISION", "IMAGE_TYPES")}
    assert values["WHISPER"] == embeddings.WHISPER
    assert values["WHISPER_REVISION"] == embeddings.WHISPER_REVISION
    from course.fake_llm import IMAGE_TYPES
    assert set(values["IMAGE_TYPES"].values()) <= set(IMAGE_TYPES)
    assert 'WhisperModel("tiny")' not in sol.STARTER


def test_the_two_data_files():
    """The screenshot is a real PNG; the question is a few seconds of 16 kHz mono 16-bit WAV."""
    png = (MODULE / "starter/screenshot.png").read_bytes()
    assert png.startswith(b"\x89PNG\r\n\x1a\n") and len(png) == 10092
    assert "10092" in LESSON
    with wave.open(str(MODULE / "starter/question.wav"), "rb") as clip:
        assert (clip.getnchannels(), clip.getsampwidth(), clip.getframerate()) == (1, 2, 16000)
        seconds = clip.getnframes() / clip.getframerate()
    assert 3 < seconds < 6 and f"{seconds:.2f}" == "4.18"
    data_files = {p.name for p in MODULE.rglob("*") if p.is_file() and p.suffix in (".png", ".wav", ".json", ".jsonl")}
    assert data_files == {"screenshot.png", "question.wav", "fake_llm.json"}


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts and f.suffix not in (".png", ".wav"):
            if f.suffix in (".webp", ".png", ".jpg", ".wav"):  # pictures and sound aren't text
                continue
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    assert "LLM_API_KEY=course-test-key" in (MODULE / "starter/.env.example").read_text()


def test_lesson_headings_that_course_testing_links_to_exist():
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", LESSON, re.MULTILINE), heading


def test_check_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors
    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name


def test_lesson_links_no_module_built_alongside():
    """Modules 40 to 43 are built side by side: the lesson names them by title, never links them.
    A learner's own folder, like work/llm-open-models/compose.yaml in a command, isn't a link."""
    for slug in ("llm-open-models", "llm-training-basics", "llm-finetune-data", "llm-finetune"):
        assert f"]({slug}" not in LESSON and f"../{slug}" not in LESSON, slug
        assert not re.search(rf"(?<!\bwork)/{slug}/", LESSON), slug
    assert not re.search(r"\bmodule \d+\b", LESSON, re.IGNORECASE)


def test_script_usage_matches_the_lesson():
    script = load_script(SCRIPT)
    describe = next(r for r in script["rules"] if r["name"] == "describe-screenshot")
    assert describe["when"] == {"has_image": True}
    assert describe["reply"]["usage"]["prompt_tokens"] == 1166
    assert "1,166 prompt\ntokens, 1,120 of them for the image" in LESSON
    assert "course-model" in script["models"] and len(script["models"]) == 1


def test_fake_llm_banner_in_the_lesson():
    r = subprocess.Popen([sys.executable, "-m", "course", "fake-llm", SLUG, "--port", "0"], cwd=ROOT,
                         stdout=subprocess.PIPE, text=True, env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    try:
        lines = []
        for line in r.stdout:
            lines.append(line)
            if line.startswith("Ready:"):
                break
    finally:
        r.terminate()
        r.wait(timeout=10)
    port = re.search(r":(\d+)/v1", lines[-1]).group(1)
    banner = "".join(lines).replace(f":{port}", ":8100")
    assert "\n".join("   " + line if line.strip() else line for line in banner.splitlines()) in LESSON


def test_lesson_pure_examples():
    """The examples that need no model: base64's size, and the word error rate."""
    data = (MODULE / "starter/screenshot.png").read_bytes()
    b64 = base64.b64encode(data).decode("ascii")
    assert f">>> len(data)\n{len(data)}\n" in LESSON
    assert f">>> data[:8]\n{data[:8]!r}\n" in LESSON
    assert f">>> len(b64)\n{len(b64)}\n" in LESSON and len(b64) == 4 * -(-len(data) // 3)
    assert f">>> b64[:20]\n{b64[:20]!r}\n" in LESSON
    said = words("Why did Git reject my push, and how do I fix it?")
    heard = words("Why did get reject my push and how do I fix it?")
    wrong = sum(a != b for a, b in zip(said, heard))
    assert (wrong, len(said)) == (1, 12) and f"{wrong / len(said):.0%}" == "8%"
    assert "one substitution out of 12 words, a WER of 1 / 12 = 8 %" in LESSON


# The lesson's examples, computed in one process in a learner's work folder with the fake model,
# then looked for in the lesson.
EXAMPLES = r'''
import base64, contextlib, io, json, sys, wave
sys.path.insert(0, "work/llm-multimodal")
import assistant
from assistant import *

out = {}
def shown(fn, *args):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        fn(*args)
    return buffer.getvalue()

def error(fn, *args):
    try:
        fn(*args)
    except Exception as err:
        return f"{type(err).__name__}: {err}"

model = WhisperModel(WHISPER, revision=WHISPER_REVISION, device="cpu", compute_type="int8")
segments, info = model.transcribe(str(QUESTION))
out["info"] = repr((info.language, round(info.language_probability, 2), round(info.duration, 2)))
out["segments"] = [f"{s.start:.1f}-{s.end:.1f}s:{s.text}" for s in segments]
part = image_part(SCREENSHOT)
out["part"] = repr((part["type"], part["image_url"]["url"][:40]))
out["describe"] = repr(describe_image(SCREENSHOT))
out["part_wav"] = error(image_part, QUESTION)
heard = transcribe(QUESTION)
out["heard"] = heard
out["transcribe_png"] = error(transcribe, SCREENSHOT)
out["answer_alone"] = repr(answer("Why was my push rejected and how do I fix it?"))
out["assist"] = repr(assist(SCREENSHOT, QUESTION)["answer"])
audio = base64.b64encode(QUESTION.read_bytes()).decode("ascii")
out["hosted"] = repr(chat([{"role": "user", "content": [
    {"type": "text", "text": "Transcribe this audio."},
    {"type": "input_audio", "input_audio": {"data": audio, "format": "wav"}}]}]))
out["rate"] = load_tts().generate("Pull the new work from the remote first.", sid=0, speed=1.0).sample_rate
out["spoken"] = speak("Pull the new work from the remote first, then push your changes again.", SPOKEN_ANSWER)
out["round_trip"] = transcribe(SPOKEN_ANSWER)["text"]
out["main"] = shown(assistant.main, ["--speak"])
b64 = base64.b64encode(SCREENSHOT.read_bytes()).decode("ascii")
bad = {
    "web": {"type": "image_url", "image_url": {"url": "https://example.com/shot.png"}},
    "no_base64": {"type": "image_url", "image_url": {"url": "data:image/png," + b64}},
    "not_png": {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(b"hello").decode()}},
    "flat": {"type": "image_url", "image_url": "data:image/png;base64," + b64},
    "audio_mime": {"type": "input_audio", "input_audio": {"data": audio, "format": "audio/wav"}},
}
out["errors"] = {name: error(chat, [{"role": "system", "content": "x"}, {"role": "user", "content": [{"type": "text", "text": "hi"}, p]}]) for name, p in bad.items()}
out["errors"]["system"] = error(chat, [{"role": "system", "content": [{"type": "text", "text": "x"}, part]}, {"role": "user", "content": "hi"}])
print(json.dumps(out))
'''


def run_examples(learner):
    from course.testing import fake_llm
    start(learner, SLUG)
    sol.solve(learner)
    with fake_llm(SCRIPT, api_key=KEY) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "course-model", "PYTHONPATH": str(ROOT / "src"), "HF_HUB_OFFLINE": "1"}
        r = subprocess.run([sys.executable, "-c", EXAMPLES], cwd=learner, env=env,
                           capture_output=True, text=True, timeout=600)
        used = [req["rule"] for req in server.model_requests]
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1]), used


def lesson_line_after(prompt: str) -> str:
    """The line the lesson shows under a `>>>` line."""
    return LESSON.split(prompt + "\n", 1)[1].split("\n", 1)[0]


def same_words(got: str, shown: str) -> bool:
    """A transcript matches what the lesson shows, word for word (punctuation and case aside), but
    for the odd word: Whisper's int8 maths, and the voice's, can differ a little between CPUs."""
    want, have = words(shown), words(got)
    return sum(w in have for w in want) >= 0.8 * len(want) and abs(len(have) - len(want)) <= 2


def close(got: float, shown: float, share: float = 0.05) -> bool:
    return abs(got - shown) <= share * shown


def test_lesson_examples_are_what_the_assistant_gives(learner):
    out, used = run_examples(learner)
    assert "default" not in used
    assert set(used) - {None} == {"describe-screenshot", "answer-with-screenshot", "answer-without-screenshot",
                         "hear-audio"}
    info = ast.literal_eval(out["info"])
    shown_info = ast.literal_eval(lesson_line_after(
        ">>> info.language, round(info.language_probability, 2), round(info.duration, 2)"))
    assert (info[0], info[2]) == (shown_info[0], shown_info[2]) and abs(info[1] - shown_info[1]) <= 0.02
    shown_segment = LESSON.split("print(f\"{segment.start:.1f}-{segment.end:.1f}s:{segment.text}\")\n...\n", 1)[1].split("\n", 1)[0]
    assert shown_segment.startswith("0.0-") and out["segments"][0].startswith("0.0-")
    text = " ".join(segment.split("s:", 1)[1] for segment in out["segments"])
    assert same_words(text, shown_segment.split("s:", 1)[1])
    for key in ("part", "describe", "answer_alone", "hosted"):
        assert f"\n{out[key]}\n" in LESSON, (key, out[key])
    assert f"\n>>> result[\"answer\"]\n{out['assist']}\n" in LESSON
    assert f"\n{out['part_wav']}\n" in LESSON
    assert f"\n{out['transcribe_png']}\n" in LESSON
    heard = out["heard"]
    shown = ast.literal_eval(lesson_line_after(">>> transcribe(QUESTION)"))
    assert same_words(heard["text"], shown["text"])
    assert {k: heard[k] for k in ("language", "seconds")} == {k: shown[k] for k in ("language", "seconds")}
    assert abs(heard["probability"] - shown["probability"]) <= 0.02
    assert out["rate"] == 24000 and ">>> audio.sample_rate\n24000\n" in LESSON
    assert close(out["spoken"], 4.83) and "SPOKEN_ANSWER)\n4.83\n" in LESSON
    assert same_words(out["round_trip"], ast.literal_eval(lesson_line_after('>>> transcribe(SPOKEN_ANSWER)["text"]')))
    # main(): the top of the lesson, the same but for the transcription's time and the transcript.
    main = out["main"].splitlines()
    top = LESSON.split("$ uv run python work/llm-multimodal/assistant.py\n", 1)[1].split("```", 1)[0].splitlines()
    assert main[0] == top[0] and main[2] == top[2]
    assert re.sub(r"transcribed in [\d.]+ s", "", main[1]) == re.sub(r"transcribed in [\d.]+ s", "", top[1]) \
        or same_words(main[1].split("(")[0], top[1].split("(")[0])
    spoken = float(re.fullmatch(r"Spoken: answer\.wav \(([\d.]+) s\)", main[3]).group(1))
    assert close(spoken, 11.7) and "`Spoken: answer.wav (11.7 s)`" in LESSON
    # The error table quotes the fake's own messages.
    errors = out["errors"]
    for name, quoted in (("web", "send the image itself, as a base64 data URL"),
                         ("web", "not a web address"),
                         ("no_base64", "it isn't a base64 data URL"),
                         ("not_png", "its data URL says image/png, but the bytes aren't that kind of image"),
                         ("flat", "Missing required parameter: 'messages[1].content[1].image_url.url'"),
                         ("system", "Supported values for a system message's content parts are: 'text'"),
                         ("audio_mime", "'audio/wav' for '")):
        assert "answered 400" in errors[name] and quoted in errors[name], (name, errors[name])
        assert quoted in LESSON, quoted


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_root_gitignore_covers_both_env_files(learner):
    start(learner, SLUG)
    (learner / "work" / SLUG / ".env").write_text((MODULE / "starter/.env.example").read_text())
    (learner / ".env").write_text("LLM_API_KEY=paste-your-key-here\n")
    for path in (f"work/{SLUG}/.env", ".env"):
        r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner, capture_output=True, text=True)
        assert r.returncode == 0, path
        shown = "\n".join("   " + line for line in r.stdout.strip().splitlines())
        assert f"\n{r.stdout.strip()}\n" in LESSON or f"\n{shown}\n" in LESSON, r.stdout
    git(learner, "add", "-A")
    tracked = git(learner, "ls-files")
    for name in ("assistant.py", "screenshot.png", "question.wav", ".env.example", "quiz.yaml", ".gitignore"):
        assert f"work/{SLUG}/{name}" in tracked, name
    assert f"work/{SLUG}/.env\n" not in tracked and "\n.env\n" not in f"\n{tracked}"
    r = subprocess.run(["git", "check-ignore", "-v", f"work/{SLUG}/answer.wav"], cwd=learner,
                       capture_output=True, text=True)
    assert r.stdout.startswith(f"work/{SLUG}/.gitignore:2:answer.wav"), r.stdout


def test_python_i_only_loads_the_file(learner):
    """`python -i assistant.py` must not run main(): the lesson opens the prompt that way at every step."""
    start(learner, SLUG)
    for code in (None, sol.parts(3)):
        if code is not None:
            sol.write(learner, code)
        r = subprocess.run([sys.executable, "-i", f"work/{SLUG}/assistant.py"], cwd=learner,
                           input="print(SCREENSHOT.name)\n", capture_output=True, text=True, timeout=120,
                           env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "LLM_BASE_URL": "http://127.0.0.1:9/v1",
                                "LLM_API_KEY": KEY, "LLM_MODEL": "course-model"})
        assert "Traceback" not in r.stderr and "AssistantError" not in r.stderr, r.stderr
        assert "screenshot.png" in r.stdout, r.stdout
    assert f"cp work/{SLUG}/.env.example work/{SLUG}/.env" in LESSON


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 4: Run it on a real model" in r.stdout
    assert "Task 5 (optional): Speak the answer back" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "4/4 tasks done" in r.stdout, r.stdout
    assert "Task 5 (optional): Speak the answer back" in r.stdout, r.stdout


def test_each_task_version_passes_its_own_task(learner):
    """The lesson builds the assistant up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    for n in range(0, 4):
        sol.write(learner, sol.parts(n))
        r = check(learner)
        for done in range(n):
            assert f"✓ Task {done + 1}: {TASK_TITLES[done]}" in r.stdout, (n, r.stdout)
        assert f"✗ Task {n + 1}: {TASK_TITLES[n]}" in r.stdout, (n, r.stdout)
    assert "There's no work/llm-multimodal/live_run.json yet" in r.stdout, r.stdout


def test_a_tracked_env_file_fails_task_4(learner):
    start(learner, SLUG)
    sol.write(learner, sol.parts(3))
    env = learner / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


C = sol.CODE


def with_(**changes):
    return {**sol.parts(3), **changes}


# Each entry: (assistant.py's parts, message(s) that must show).
MISTAKES = {
    # Task 1
    "b64_bytes": (with_(image_part=swap(C["image_part"], '.decode("ascii")', "")), ("b'...'",)),
    "no_base64_marker": (with_(image_part=swap(C["image_part"], ";base64,", ",")), ("missing \";base64\"",)),
    "file_path_url": (with_(image_part=swap(C["image_part"], 'f"data:{mime};base64,{b64}"', "str(path)")),
                      ("A file path means nothing",)),
    "url_not_nested": (with_(image_part=swap(C["image_part"], '{"url": f"data:{mime};base64,{b64}"}',
                                             'f"data:{mime};base64,{b64}"')), ("one level down",)),
    "case_sensitive": (with_(image_part=swap(C["image_part"], "path.suffix.lower()", "path.suffix")),
                       ("cameras write .JPG",)),
    "read_text": (with_(image_part=swap(C["image_part"], "path.read_bytes()", "path.read_text().encode()")),
                  ("read_bytes()",)),
    "no_type_check": (with_(image_part=swap(C["image_part"], "IMAGE_TYPES.get(path.suffix.lower())",
                                            'IMAGE_TYPES.get(path.suffix.lower(), "image/png")')),
                      ("Gemini doesn't read GIFs",)),
    "size_constant": (with_(image_part=swap(C["image_part"], "len(data) > max_bytes", "len(data) > MAX_IMAGE_BYTES")),
                      ("the max_bytes parameter",)),
    "image_own_message": (with_(describe_image='''def describe_image(path, question=DESCRIBE_QUESTION):
    messages = [
        {"role": "system", "content": DESCRIBE_SYSTEM},
        {"role": "user", "content": question},
        {"role": "user", "content": [image_part(path)]},
    ]
    return chat(messages)
'''), ("sent 3 messages",)),
    "image_in_system": (with_(describe_image='''def describe_image(path, question=DESCRIBE_QUESTION):
    messages = [
        {"role": "system", "content": [{"type": "text", "text": DESCRIBE_SYSTEM}, image_part(path)]},
        {"role": "user", "content": question},
    ]
    return chat(messages)
'''), ("Supported values for a system message", "refused the image part")),
    "question_constant": (with_(describe_image=swap(C["describe_image"], '"text": question}', '"text": DESCRIBE_QUESTION}')),
                          ("Use the\nquestion parameter", )),
    "image_part_no_path": (with_(image_part=swap(C["image_part"], "    path = Path(path)\n", "")),
                           ("image_part() given the path as a string raised AttributeError",)),
    # Task 2
    "text_only": (with_(transcribe=swap(C["transcribe"], '    return {\n        "text": text,', '    return text\n    return {\n        "text": text,')),
                  ("gave back only the text",)),
    "no_strip": (with_(transcribe=swap(C["transcribe"], "for segment in segments).strip()", "for segment in segments)")),
                 (".strip()",)),
    "loads_every_call": (with_(transcribe=swap(C["transcribe"], "model = whisper_model()",
                                               'model = WhisperModel(WHISPER, revision=WHISPER_REVISION, device="cpu", compute_type="int8")')),
                         ("builds a WhisperModel itself",)),
    "no_wav_check": (with_(transcribe=swap(C["transcribe"], '''    try:
        with wave.open(str(path), "rb"):
            pass
    except (wave.Error, EOFError) as err:
        raise ValueError(f"{path.name} isn't a WAV audio file ({err})") from None
''', "")), ("IndexError",)),
    "no_eof": (with_(transcribe=swap(C["transcribe"], "except (wave.Error, EOFError)", "except wave.Error")),
               ("EOFError",)),
    "seconds_is_took": (with_(transcribe=swap(C["transcribe"], '"seconds": round(info.duration, 2)', '"seconds": round(took, 2)')),
                        ("info.duration",)),
    "clock_before_join": (with_(transcribe=swap(C["transcribe"], """    text = "".join(segment.text for segment in segments).strip()
    took = time.perf_counter() - start
""", """    took = time.perf_counter() - start
    text = "".join(segment.text for segment in segments).strip()
""")), ("but Whisper worked for at least",)),
    "transcribe_no_path": (with_(transcribe=swap(C["transcribe"], "    path = Path(path)\n", "")),
                           ("transcribe() given the path as a string should work like a Path",)),
    # Task 3
    "description_in_system": (with_(answer='''def answer(question, description=None):
    system = ANSWER_SYSTEM
    if description:
        system += "\\n\\n" + SCREENSHOT_NOTE + description
    return chat([{"role": "system", "content": system}, {"role": "user", "content": question}])
'''), ("put the description in the system prompt",)),
    "question_first": (with_(answer='''def answer(question, description=None):
    messages = [{"role": "system", "content": ANSWER_SYSTEM}, {"role": "user", "content": question}]
    if description:
        messages.append({"role": "user", "content": SCREENSHOT_NOTE + description})
    return chat(messages)
'''), ("sent the question before the description",)),
    "heard_dict": (with_(assist=swap(C["assist"], 'answer(heard["text"], description)', "answer(heard, description)")),
                   ("whole dictionary to answer()",)),
    "no_description": (with_(assist=swap(C["assist"], 'answer(heard["text"], description)', 'answer(heard["text"])')),
                       ("without the screenshot's description",)),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    code, messages = MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, code)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    flat = " ".join(r.stdout.split())
    for message in messages:
        assert " ".join(message.split()) in flat, r.stdout


def test_transcribe_with_a_named_language_passes_task_2(learner):
    """With language="en", faster-whisper gives language_probability as the int 1: that's right."""
    start(learner, SLUG)
    sol.write(learner, with_(transcribe=swap(C["transcribe"], "model.transcribe(str(path))",
                                             'model.transcribe(str(path), language="en")')))
    r = check(learner)
    assert "✓ Task 2: Transcribe a voice question" in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "no_cleaning": (swap(C["speak"], "clean = re.sub(UNSPEAKABLE, \" \", text)", "clean = text"), "went missing"),
    "no_empty_check": (swap(C["speak"], "    if not clean.strip():\n        raise ValueError(\"There's nothing to say: the text is empty\")\n", ""),
                       "nothing to say"),
    "wrong_rate": (swap(C["speak"], "audio.samples, audio.sample_rate)", "audio.samples, 16000)"), "but the voice makes 24000"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    speak, message = OPTIONAL_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, {**sol.parts(3), "speak": speak})
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗ Task 5 (optional)" in r.stdout and message in " ".join(r.stdout.split()), r.stdout


# Task 4: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
DESCRIBED, ANSWERED = sol.LIVE_CALLS
LIVE_MISTAKES = {
    "no_record": (None, {}, "There's no work/llm-multimodal/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([dict(c, model="course-model") for c in sol.LIVE_CALLS], {}, "from a run on the course's fake model"),
    "rate_limited": ([call("error: quota exceeded", message_count=2, status=429)] * 3, {}, "429 is a free-tier rate limit"),
    "no_image_model": ([call("model does not support image input", message_count=2, status=400), ANSWERED, ANSWERED],
                       {}, "the screenshot was never described"),
    "answer_without_description": ([DESCRIBED, dict(ANSWERED, message_count=2)], {}, "wasn't answered with the description"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(learner, name):
    calls, kwargs, message = LIVE_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, sol.parts(3))
    if calls is not None:
        sol.write_live_run(learner, calls, **kwargs)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 4: Run it on a real model" in r.stdout, r.stdout
    assert message in " ".join(r.stdout.split()), r.stdout


def test_a_long_real_reply_and_retried_429s_still_pass_task_4(learner):
    """Real models write long answers, and a 429 that chat() retried leaves an extra call."""
    start(learner, SLUG)
    sol.write(learner, sol.parts(3))
    long = "The screenshot shows a terminal window with a dark background. " * 8
    calls = [call("rate limited", message_count=2, status=429), dict(DESCRIBED, reply_preview=long[:300]),
             dict(ANSWERED, reply_preview=long[:300], model="qwen3-vl:2b-instruct")]
    sol.write_live_run(learner, calls)
    r = check(learner)
    assert "✓ Task 4: Run it on a real model" in r.stdout, r.stdout


def test_live_command_in_curriculum():
    import shlex
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert shlex.split(entry["live"]) == ["uv", "run", "python", f"work/{SLUG}/assistant.py"]
    assert entry["requires"] == ["llm-open-models"] and entry["optional"] is True
    assert entry["needs_models"] == ["whisper-tiny", "kitten-tts"]
    assert f"It runs `{entry['live']}`" in LESSON
    assert f"uv run course live {SLUG}" in LESSON
