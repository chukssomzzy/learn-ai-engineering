"""A chunker"""

import random

from _checks import TASK7, expect_raises, solution

from course.testing import call, expect, get_function
from course.tokenizer import count_tokens

OPTIONAL = True

WORDS = ["cafe", "naive", "hello", "world", "test", "sentence", "over", "facade",
        "a", "I", "the", "quick", "brown", "fox", "jumps"]
UNICODE_WORDS = ["café", "naïve", "über", "façade", "日本語", "😀", "I"]


def _chunk_func():
    return get_function(solution("chunker.py"), "chunk")


def _reconstructs(chunks, text):
    if not chunks:
        return text == ""
    rebuilt = chunks[0]["text"] + "".join(c["text"][c["overlap"]:] for c in chunks[1:])
    return rebuilt == text


def test_chunk_of_empty_text_is_empty():
    """chunk("", ...) returns no chunks at all"""
    chunk = _chunk_func()
    got = call(chunk, "", 10, 2)
    expect(got == [], f'chunk("", 10, 2) gave {got!r}, but empty text has nothing to chunk: it '
           "should give back an empty list.", see=TASK7)


def test_chunk_raises_when_overlap_is_not_smaller_than_max_tokens():
    """chunk() raises ValueError when overlap >= max_tokens"""
    chunk = _chunk_func()
    expect_raises(chunk, ("One short sentence.", 5, 5), ValueError,
                  "overlap equal to (or bigger than) max_tokens", TASK7)


def test_chunk_prefers_a_sentence_boundary():
    """chunk() splits between sentences, not mid-sentence, when a whole sentence still fits"""
    chunk = _chunk_func()
    text = "Short one. Short two. Short three."
    got = call(chunk, text, count_tokens("Short one. Short two. "), 0)
    expect(_reconstructs(got, text), f"chunk({text!r}, ...) doesn't rebuild the original text: "
           f"{got!r}.", see=TASK7)
    expect(all(t.endswith(". ") or t.endswith(".") for t in (c["text"] for c in got)),
           f"chunk({text!r}, ...) gave {got!r}: with room for whole sentences, every chunk "
           "should end right after a sentence, not partway through one.", see=TASK7)


def test_chunk_hard_splits_one_long_sentence():
    """chunk() cuts a single sentence that's longer than max_tokens, into more than one chunk"""
    chunk = _chunk_func()
    text = "word " * 80 + "end."
    got = call(chunk, text, 10, 2)
    expect(len(got) > 1, f"A sentence this long needs more than one chunk at max_tokens=10, but "
           f"chunk() gave back only {len(got)}.", see=TASK7)
    expect(_reconstructs(got, text), "chunk() on one long sentence doesn't rebuild the original "
           "text when the chunks are joined (minus their overlaps).", see=TASK7)


def test_overlap_actually_repeats_the_previous_chunk_not_just_any_text():
    """a non-zero overlap is really the end of the chunk before it, not just filler text.

    Not filler that merely makes the reconstruction arithmetic work out."""
    chunk = _chunk_func()
    text = "word " * 80 + "end."
    got = call(chunk, text, 10, 3)
    non_trivial = [c for c in got if c["overlap"] > 0]
    expect(len(non_trivial) >= 1, f"chunk({text!r}, 10, 3) gave back no chunk with overlap > 0 "
           f"at all ({got!r}): a sentence this long, split into several chunks with overlap=3, "
           "should actually use some of that overlap.", see=TASK7)
    for i, c in enumerate(got):
        if i == 0 or c["overlap"] == 0:
            continue
        prefix, want = c["text"][:c["overlap"]], got[i - 1]["text"][-c["overlap"]:]
        expect(prefix == want, f"Chunk {i}'s first {c['overlap']} character(s), {prefix!r}, "
               f"aren't the last {c['overlap']} character(s) of chunk {i - 1}'s own text, "
               f"{want!r}: overlap must actually repeat the previous chunk's end, not just be "
               "however many leading characters reconstruction happens to throw away.",
               see=TASK7)


def test_every_chunk_fits_inside_max_tokens():
    """every chunk's own text (overlap included) is at most max_tokens tokens"""
    chunk = _chunk_func()
    text = ("The quick brown fox jumps over the lazy dog. It happened again yesterday, and "
            "nobody who saw it quite believed their eyes at first. Testing one two three four "
            "five six seven eight nine ten eleven twelve thirteen fourteen fifteen.")
    got = call(chunk, text, 12, 3)
    for c in got:
        n = count_tokens(c["text"])
        expect(n <= 12 or len(c["text"][c["overlap"]:]) == 1,
               f"One of your chunks has {n} tokens, over max_tokens=12: {c!r}. (A chunk may only "
               "go over if its own new content is a single character that alone costs more than "
               "that.)", see=TASK7)


def test_chunk_matches_the_reconstruction_property_on_random_text():
    """for many random texts, joining the chunks (minus their overlaps) rebuilds the input"""
    chunk = _chunk_func()
    rng = random.Random(20261230)
    pool = WORDS + UNICODE_WORDS
    for trial in range(40):
        n_words = rng.randint(3, 40)
        pieces = []
        for _ in range(n_words):
            pieces.append(rng.choice(pool))
            if rng.random() < 0.2:
                pieces.append(rng.choice([".", "!", "?"]))
        text = " ".join(pieces).replace(" .", ".").replace(" !", "!").replace(" ?", "?")
        if not text:
            continue
        max_tokens = rng.randint(8, 20)
        overlap = rng.randint(0, max(0, max_tokens - 4))
        got = call(chunk, text, max_tokens, overlap)
        expect(_reconstructs(got, text),
               f"chunk({text!r}, {max_tokens}, {overlap}) (trial {trial}) doesn't rebuild the "
               f"original text when its chunks are joined, each stripped of its own overlap: "
               f"{got!r}.", see=TASK7)
        for c in got:
            n = count_tokens(c["text"])
            expect(n <= max_tokens or len(c["text"][c["overlap"]:]) == 1,
                   f"chunk({text!r}, {max_tokens}, {overlap}) (trial {trial}) made a chunk of "
                   f"{n} tokens, over max_tokens={max_tokens}: {c!r}.", see=TASK7)
