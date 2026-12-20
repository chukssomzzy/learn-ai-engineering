"""Transcribe a voice question"""

import ast
import time
import wave

from _checks import (QUESTION_WORDS, TASK2, WHISPER, assistant, overlap, question, raises, run,
                     screenshot, short, words)

from course.testing import expect, fail, work_dir

KEYS = ("text", "language", "probability", "seconds", "took")
PAUSE = 0.3  # seconds the timed Whisper below waits before its first segment


class TimedWhisper:
    """The learner's Whisper, with a pause before the first segment comes out of the generator.

    It notes when transcribe() was called and when the last segment came out, so the check knows
    the least time a clock around the whole transcription must show, on any computer."""

    def __init__(self, model):
        self.model = model
        self.called = self.last = None

    def transcribe(self, *args, **kwargs):
        self.called = time.perf_counter()
        segments, info = self.model.transcribe(*args, **kwargs)
        return self.segments(segments), info

    def segments(self, segments):
        time.sleep(PAUSE)
        for segment in segments:
            self.last = time.perf_counter()
            yield segment
        self.last = time.perf_counter()


def timed(a):
    """Make the learner's whisper_model() give back a TimedWhisper around the real model."""
    real = a.whisper_model
    timer = TimedWhisper(None)

    def whisper_model():
        timer.model = real()
        return timer

    a.whisper_model = whisper_model
    return timer


def test_transcribe_hears_the_question():
    """transcribe() gives back the question's words, its language and how long it is"""
    a = assistant()
    path = question()
    with wave.open(str(path), "rb") as clip:
        length = clip.getnframes() / clip.getframerate()
    timer = timed(a)
    got = run(a, "transcribe", path, task="Task 2", see=TASK2)
    if isinstance(got, str):
        fail("transcribe() gave back only the text. Give back a dictionary with \"text\", "
             "\"language\", \"probability\", \"seconds\" and \"took\".", see=WHISPER)
    expect(isinstance(got, dict), f"transcribe() gave back {short(got)}, but it should give back a "
           "dictionary.", see=WHISPER)
    missing = [key for key in KEYS if key not in got]
    expect(not missing, f"transcribe()'s dictionary has no {', '.join(repr(k) for k in missing)}. "
           f"It needs all of: {', '.join(KEYS)}.", see=WHISPER)
    text = got["text"]
    if not isinstance(text, str):
        fail(f"transcribe()'s \"text\" is {short(text)}. Whisper gives back segments, lazily: join "
             "their text into one string, \"\".join(segment.text for segment in segments).",
             see=WHISPER)
    heard = words(text)
    share = overlap(QUESTION_WORDS, heard)
    expect(share >= 0.8,
           f"transcribe(QUESTION) heard {text!r}, but the question says \"Why was my push "
           "rejected, and how do I fix it?\". Join the text of EVERY segment, and transcribe the "
           "file you were given.", see=WHISPER)
    expect(text == text.strip(),
           f"transcribe()'s \"text\" is {text!r}: each segment's text starts with a space, so the "
           "joined text does too. Take it off with .strip().", see=WHISPER)
    expect(got["language"] == "en",
           f"transcribe()'s \"language\" is {short(got['language'])}, but it should be what Whisper "
           "detected, info.language: \"en\" for this English question.", see=WHISPER)
    probability = got["probability"]
    # An int 1 is right too: with language="en", Whisper doesn't detect, and is exactly 1 sure.
    expect(isinstance(probability, (int, float)) and not isinstance(probability, bool)
           and 0.5 <= probability <= 1,
           f"transcribe()'s \"probability\" is {short(probability)}, but it should be how sure "
           "Whisper is of the language, info.language_probability, a number from 0 to 1 (rounded "
           "to 2 places).", see=WHISPER)
    seconds = got["seconds"]
    expect(isinstance(seconds, (int, float)) and abs(seconds - length) < 0.02,
           f"transcribe()'s \"seconds\" is {short(seconds)}, but question.wav is {length:.2f} "
           "seconds long. Give back info.duration, the audio's length.", see=WHISPER)
    took = got["took"]
    expect(isinstance(took, (int, float)) and 0 < took < 300,
           f"transcribe()'s \"took\" is {short(took)}, but it should be how many seconds Whisper "
           "took: time.perf_counter() before transcribe(), and again after you've joined the "
           "segments' text.", see=WHISPER)
    if timer.called is not None and timer.last is not None:
        least = timer.last - timer.called
        expect(took >= least - 0.1,  # room for a clock rounded to 1 place
               f"transcribe()'s \"took\" is {took} s, but Whisper worked for at least "
               f"{least:.2f} s here. segments is a generator: Whisper does its work while you loop "
               "over it. Stop the clock after the line that joins the segments' text, not right "
               "after model.transcribe().", see=WHISPER)


def test_transcribe_loads_whisper_once():
    """transcribe() uses whisper_model(), which loads Whisper only once"""
    source = (work_dir() / "assistant.py").read_text()
    tree = ast.parse(source)
    func = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "transcribe"),
                None)
    expect(func is not None, "I can't find `def transcribe(path):` in your assistant.py.",
           see=TASK2)
    loads = [n for n in ast.walk(func) if isinstance(n, ast.Call)
             and getattr(n.func, "id", getattr(n.func, "attr", None)) == "WhisperModel"]
    expect(not loads,
           "transcribe() builds a WhisperModel itself, so Whisper loads again (a second or two) on "
           "every call. Use the given whisper_model(), which loads it the first time and keeps it.",
           see=WHISPER)


def test_transcribe_refuses_what_isnt_audio(tmp_path):
    """a missing file, an image and an empty file get a clear error, not a crash deep in Whisper"""
    a = assistant()
    err = raises(a, "transcribe", tmp_path / "nowhere.wav")
    expect(isinstance(err, FileNotFoundError),
           "transcribe() on a file that doesn't exist should raise FileNotFoundError, but it "
           + ("gave back a result." if err is None else f"raised {type(err).__name__}: {err}.")
           + " Check path.is_file() first.", see=TASK2)
    err = raises(a, "transcribe", str(tmp_path / "nowhere.wav"))
    expect(isinstance(err, FileNotFoundError),
           "transcribe() given the path as a string should work like a Path, but it "
           + ("gave back a result." if err is None else f"raised {type(err).__name__}: {err}.")
           + " Start with path = Path(path), so a string works too.", see=TASK2)
    err = raises(a, "transcribe", screenshot())
    if isinstance(err, IndexError):
        fail("transcribe(SCREENSHOT) crashed inside Whisper with IndexError: FFmpeg opened the "
             "PNG as an image and found no sound in it. Check that the file is a WAV before "
             "Whisper sees it: wave.open() raises wave.Error for anything else; turn that into "
             "ValueError.", see=TASK2)
    expect(isinstance(err, ValueError),
           "transcribe(SCREENSHOT), on an image, should raise ValueError saying it isn't a WAV "
           "file, but it "
           + ("gave back a result." if err is None else f"raised {type(err).__name__}: {err}.")
           + " Open it with wave.open() first, and turn wave.Error into ValueError.", see=TASK2)
    empty = tmp_path / "empty.wav"
    empty.write_bytes(b"")
    err = raises(a, "transcribe", empty)
    expect(isinstance(err, ValueError),
           "transcribe() on an empty .wav file should raise ValueError, but it "
           + ("gave back a result." if err is None else f"raised {type(err).__name__}: {err}.")
           + " wave.open() raises EOFError for an empty file: catch it with wave.Error, "
           "`except (wave.Error, EOFError)`.", see=TASK2)
