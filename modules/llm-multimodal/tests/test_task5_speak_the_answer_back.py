"""Speak the answer back"""

import wave

from _checks import TASK5, TTS, assistant, overlap, raises, run, short, words

from course.testing import expect, fail

OPTIONAL = True

SENTENCE = "Pull the new work from the remote first, then push your changes again."
MARKED_UP = "Run `git pull` first (it brings in the new work), then push again."


def heard(path) -> str:
    """What the course's Whisper hears in a WAV file."""
    from course.embeddings import load_whisper

    segments, _ = load_whisper().transcribe(str(path), language="en")
    return "".join(segment.text for segment in segments)


def read_wav(path, call):
    if not path.is_file():
        fail(f"{call} didn't write a file at the path it was given. Pass path to "
             "sherpa_onnx.write_wave(str(path), audio.samples, audio.sample_rate).", see=TTS)
    try:
        with wave.open(str(path), "rb") as clip:
            return clip.getnchannels(), clip.getframerate(), clip.getnframes() / clip.getframerate()
    except (wave.Error, EOFError) as err:
        fail(f"{call} wrote a file that isn't a WAV ({err}). Write it with "
             "sherpa_onnx.write_wave(str(path), audio.samples, audio.sample_rate).", see=TTS)


def test_speak_writes_a_wav_that_says_the_text(tmp_path):
    """speak() writes a WAV file of the text, and Whisper hears the same words in it"""
    a = assistant()
    path = tmp_path / "answer.wav"
    got = run(a, "speak", SENTENCE, path, task="Task 5", see=TASK5)
    channels, rate, seconds = read_wav(path, "speak(text, path)")
    count = len(words(SENTENCE))
    from course.embeddings import load_tts

    voice = load_tts().sample_rate
    expect(channels == 1,
           f"speak() wrote a WAV with {channels} channels, but the voice makes one. Write "
           "audio.samples as they came.", see=TTS)
    expect(rate == voice,
           f"speak() wrote the WAV at {rate} samples a second, but the voice makes {voice}, so it "
           "plays at the wrong speed. Pass audio.sample_rate to write_wave: "
           "sherpa_onnx.write_wave(str(path), audio.samples, audio.sample_rate).", see=TTS)
    expect(0.15 * count <= seconds <= 1.2 * count,
           f"speak() wrote {seconds:.1f} seconds of audio for a sentence of {count} words: that "
           "isn't speech at a normal pace. Pass audio.samples and audio.sample_rate to "
           "write_wave, as they came, and speed=1.0 to generate().", see=TTS)
    expect(isinstance(got, (int, float)) and abs(got - seconds) < 0.1,
           f"speak() gave back {short(got)}, but the file is {seconds:.2f} seconds long. Give back "
           "len(audio.samples) / audio.sample_rate (rounded to 2 places).", see=TTS)
    back = heard(path)
    share = overlap(words(SENTENCE), words(back))
    expect(share >= 0.75,
           f"Whisper heard {back.strip()!r} in speak()'s file, but the text was {SENTENCE!r}. Say "
           "the text you were given: load_tts().generate(text, sid=0, speed=1.0).", see=TTS)


def test_speak_takes_out_what_the_voice_cant_say(tmp_path):
    """speak() takes out backticks and brackets first, so the words next to them aren't lost"""
    a = assistant()
    path = tmp_path / "marked.wav"
    run(a, "speak", MARKED_UP, path, task="Task 5", see=TASK5)
    read_wav(path, "speak(text, path)")
    back = words(heard(path))
    lost = [w for w in ("pull", "work") if w not in back]
    expect(not lost,
           f"Whisper heard {' '.join(back)!r} for {MARKED_UP!r}: {', '.join(lost)} went missing. The "
           "voice leaves out any \"word\" its dictionary lacks, and \"pull`\" or \"work),\", with "
           "the punctuation stuck on, aren't words it knows. Replace what it can't say with spaces "
           "first: "
           "re.sub(UNSPEAKABLE, \" \", text).", see=TTS)
    err = raises(a, "speak", "``  ()", tmp_path / "nothing.wav")
    expect(isinstance(err, ValueError),
           "speak() with nothing to say (only backticks and brackets) should raise ValueError, "
           "but it " + ("wrote a file." if err is None else f"raised {type(err).__name__}: {err}.")
           + " After cleaning the text, check that something is left: if not clean.strip(): "
           "raise ValueError(...).", see=TTS)
