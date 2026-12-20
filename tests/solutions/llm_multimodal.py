"""Reference solution for llm-multimodal: an assistant with eyes and ears, built in 5 tasks (Tasks
1-4 required, 5 optional). Task 4 runs it on a real model: its record is live_run.json.

The learner writes one file, assistant.py: the starter with its stubs filled in. `build(**parts)`
swaps a part (named after its function) for other code, so a module test can plant one mistake
and keep everything else right.
"""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "modules/llm-multimodal"
STARTER = (MODULE / "starter/assistant.py").read_text()
FILE = "work/llm-multimodal/assistant.py"


def stubs(starter: str) -> dict:
    """Each function's stub in a starter: its def line, docstring and `raise NotImplementedError`."""
    return {m.group(1): m.group(0) for m in re.finditer(
        r"^def (\w+)\((?:(?!\ndef ).)*?\n    raise NotImplementedError\n", starter, re.MULTILINE | re.DOTALL)}


STUBS = stubs(STARTER)

CODE = {
    "image_part": '''def image_part(path, max_bytes=MAX_IMAGE_BYTES):
    """Task 1: the image file as a content part, {"type": "image_url", "image_url": {"url":
    "data:image/png;base64,..."}}. A missing file, a type not in IMAGE_TYPES, or a file bigger
    than max_bytes raises an error before anything is sent."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"There's no image at {path}")
    mime = IMAGE_TYPES.get(path.suffix.lower())
    if mime is None:
        raise ValueError(f"{path.name} isn't a PNG, JPEG or WEBP image")
    data = path.read_bytes()
    if len(data) > max_bytes:
        raise ValueError(f"{path.name} is {len(data):,} bytes: the limit is {max_bytes:,}")
    b64 = base64.b64encode(data).decode("ascii")
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
''',
    "describe_image": '''def describe_image(path, question=DESCRIBE_QUESTION):
    """Task 1: send the image with a question about it. Give back the model's description."""
    messages = [
        {"role": "system", "content": DESCRIBE_SYSTEM},
        {"role": "user", "content": [
            {"type": "text", "text": question},
            image_part(path),
        ]},
    ]
    return chat(messages)
''',
    "transcribe": '''def transcribe(path):
    """Task 2: what is said in a WAV file, with Whisper. Give back a dictionary: "text", "language",
    "probability", "seconds" (how long the audio is) and "took" (how long Whisper took)."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"There's no audio file at {path}")
    try:
        with wave.open(str(path), "rb"):
            pass
    except (wave.Error, EOFError) as err:
        raise ValueError(f"{path.name} isn't a WAV audio file ({err})") from None
    model = whisper_model()
    start = time.perf_counter()
    segments, info = model.transcribe(str(path))
    text = "".join(segment.text for segment in segments).strip()
    took = time.perf_counter() - start
    return {
        "text": text,
        "language": info.language,
        "probability": round(info.language_probability, 2),
        "seconds": round(info.duration, 2),
        "took": round(took, 2),
    }
''',
    "answer": '''def answer(question, description=None):
    """Task 3: ask the assistant the question, with the screenshot's description if there is
    one. Give back its answer."""
    messages = [{"role": "system", "content": ANSWER_SYSTEM}]
    if description:
        messages.append({"role": "user", "content": SCREENSHOT_NOTE + description})
    messages.append({"role": "user", "content": question})
    return chat(messages)
''',
    "assist": '''def assist(image_path, audio_path):
    """Task 3: describe the image, transcribe the question, and answer it. Give back a dictionary:
    "description", "heard" (what transcribe() gave back) and "answer"."""
    description = describe_image(image_path)
    heard = transcribe(audio_path)
    reply = answer(heard["text"], description)
    return {"description": description, "heard": heard, "answer": reply}
''',
    "speak": '''def speak(text, path):
    """Task 5 (optional): say the text with the course's voice, into a WAV file at path, after
    taking out the characters it can't say (backticks, brackets...). Give back how many seconds of
    audio it wrote."""
    clean = re.sub(UNSPEAKABLE, " ", text)
    if not clean.strip():
        raise ValueError("There's nothing to say: the text is empty")
    audio = load_tts().generate(clean, sid=0, speed=1.0)
    sherpa_onnx.write_wave(str(path), audio.samples, audio.sample_rate)
    return round(len(audio.samples) / audio.sample_rate, 2)
''',
}

TASKS = {1: ["image_part", "describe_image"], 2: ["transcribe"], 3: ["answer", "assist"],
         5: ["speak"]}


def build(**parts: str) -> str:
    unknown = set(parts) - set(STUBS)
    assert not unknown, unknown
    text = STARTER
    for name, code in parts.items():
        assert STUBS[name] in text, name
        text = text.replace(STUBS[name], code, 1)
    return text


def parts(task: int) -> dict:
    """The parts written by the end of this task (5 for the optional one)."""
    return {name: CODE[name] for n, names in TASKS.items() if n <= task for name in names}


SOLUTION = build(**parts(5))


def write(learner: Path, code: dict | None = None) -> None:
    """Write assistant.py: the given parts (all of them by default), stubs for the rest."""
    (learner / FILE).write_text(build(**(parts(5) if code is None else code)))


LIVE = "work/llm-multimodal/live_run.json"


def live_call(preview: str, *, message_count: int, status: int = 200,
              model: str = "gemini-3.5-flash-lite", prompt_tokens: int = 1180) -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": "stop" if status == 200 else None,
            "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": 80,
                      "total_tokens": prompt_tokens + 80},
            "reply_preview": preview, "seconds": 2.1, "message_count": message_count}


# A good live run: the screenshot's description (2 messages), then the answer (3 messages).
LIVE_CALLS = [
    live_call("The screenshot shows a terminal where `git push origin main` was rejected: "
              "\"! [rejected] main -> main (fetch first)\". The remote has commits you don't have.",
              message_count=2),
    live_call("Your push was rejected because the remote branch has commits that aren't in your "
              "local branch. Run `git pull` first, then `git push` again.", message_count=3,
              prompt_tokens=190),
]


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True, **top) -> None:
    """Write work/llm-multimodal/live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-multimodal", "when": "2026-12-19T10:00:00+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": LIVE_CALLS if calls is None else calls, **top}
    (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        subprocess.run([*git, "add", LIVE], cwd=learner, check=True)
        subprocess.run([*git, "commit", "-q", "-m", "Live run"], cwd=learner, check=True)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-4: Task 5 isn't done."""
    write(learner, parts(3))
    write_live_run(learner)
