"""Chunk size and overlap"""

from _checks import (DEV_IDS, EXPERIMENTS, NOISE, SIZES, TASK2, check_entry, check_experiments,
                     lessons, ref_words, run, solution)

from course.testing import expect, fail

MINI = {"slug": "mini", "title": "Mini", "track": "Test",
        "text": "one two three four five six seven eight nine ten"}


def texts(got, call):
    if not isinstance(got, list) or not all(isinstance(c, dict) and "text" in c for c in got):
        fail(f"{call} should give back a list of chunk dictionaries: end with "
             "`return make_chunks(lesson, texts)`, where texts is your list of strings.", see=TASK2)
    return [chunk["text"] for chunk in got]


def test_chunk_words_small():
    """chunk_words() cuts windows of `size` words, each starting `overlap` words back"""
    s = solution()
    call = "chunk_words(lesson, 4, 1)"
    got = run(s, "chunk_words", MINI, 4, 1, task="Task 2", see=TASK2)
    got = texts(got, call)
    want = ["one two three four", "four five six seven", "seven eight nine ten"]
    if got == ["one two three four", "five six seven eight", "nine ten"]:
        fail(f"{call} gave {got}: no overlap. Each chunk starts `overlap` words before the end "
             "of the one before: move the start on by size - overlap words, not size.", see=SIZES)
    if got[:3] == want and len(got) > 3:
        fail(f"{call} gave {got}: the last chunk(s) after {want[-1]!r} only repeat the end of the "
             "one before. Stop as soon as a chunk reaches the last word "
             "(start + size >= len(words)).", see=TASK2)
    if got and isinstance(got[0], str) and " " not in got[0] and len(got[0]) > 4:
        fail(f"{call} gave {got[:2]}...: join each chunk's words with a space, \" \".join(...).",
             see=TASK2)
    expect(got == want,
           f"{call} on the words 'one' to 'ten' gave {got}, but it should give {want}: chunks of "
           "4 words, each starting 1 word before the end of the one before.", see=SIZES)
    got = texts(run(s, "chunk_words", MINI, 5, 0, task="Task 2", see=TASK2), "chunk_words(lesson, 5, 0)")
    expect(got == ["one two three four five", "six seven eight nine ten"],
           f"chunk_words(lesson, 5, 0) gave {got}: with no overlap, the 10 words make two chunks "
           "of 5. Use the parameters size and overlap.", see=SIZES)
    chunks = run(s, "chunk_words", MINI, 4, 1, task="Task 2", see=TASK2)
    expect([c.get("id") for c in chunks] == ["mini#0", "mini#1", "mini#2"],
           f"chunk_words()'s chunks have the ids {[c.get('id') for c in chunks]}: build them with "
           "the given make_chunks(lesson, texts), which numbers them.", see=TASK2)


def test_chunk_words_on_the_lessons():
    """chunk_words() cuts every lesson the way the lesson shows, for each setting"""
    s = solution()
    for size, overlap in [(100, 0), (100, 25), (200, 50)]:
        for lesson in lessons():
            got = texts(run(s, "chunk_words", lesson, size, overlap, task="Task 2", see=TASK2),
                        f"chunk_words(lesson, {size}, {overlap})")
            want = ref_words(lesson, size, overlap)
            if got != want:
                first = next((n for n, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
                fail(f"chunk_words({lesson['slug']}, {size}, {overlap}) gave {len(got)} chunks, and "
                     f"chunk {first} differs from what it should be ({len(want)} chunks in all). "
                     f"It should start: {want[first][:80]!r}. Split the text with "
                     ".split() (any whitespace), and take words[start:start + size].", see=SIZES)


def test_verdict():
    """verdict() says "beats the noise" only when the flips are too lopsided for luck"""
    s = solution()
    before = {f"q{n}": None for n in range(1, 9)}
    six = dict(before, q1=1, q2=2, q3=3, q4=4, q5=5, q6=1)
    got = run(s, "verdict", before, six, task="Task 2", see=TASK2)
    if got in ("better", "beats noise", "real change"):
        fail(f"verdict() gave {got!r}. Give back exactly one of \"beats the noise\", \"worse\" or "
             "\"no real change\".", see=NOISE)
    expect(got == "beats the noise",
           f"verdict(before, after) gave {got!r} when 6 cases were fixed at recall@5 and none "
           "broken. coin_chance(6, 0) is 0.03, below 0.05: that's \"beats the noise\".", see=NOISE)
    got = run(s, "verdict", six, before, task="Task 2", see=TASK2)
    if got == "beats the noise":
        fail("verdict() said \"beats the noise\" when 6 cases were BROKEN and none fixed. Check "
             "which way the flips went: more fixed than broken is a gain, more broken is "
             "\"worse\".", see=NOISE)
    expect(got == "worse",
           f"verdict(before, after) gave {got!r} when 6 cases were broken and none fixed: that's "
           "\"worse\", as lopsided as a gain, the other way.", see=NOISE)
    five = dict(before, q1=1, q2=2, q3=3, q4=4, q5=5)
    got = run(s, "verdict", before, five, task="Task 2", see=TASK2)
    if got == "beats the noise":
        fail("verdict() said \"beats the noise\" for 5 fixed and 0 broken. coin_chance(5, 0) is "
             "0.0625: luck does that about 1 time in 16, which isn't below 0.05. Compare "
             "coin_chance(len(fixed), len(broken)) with 0.05, with <.", see=NOISE)
    expect(got == "no real change",
           f"verdict() gave {got!r} for 5 fixed and 0 broken: that's \"no real change\".", see=NOISE)
    got = run(s, "verdict", before, before, task="Task 2", see=TASK2)
    expect(got == "no real change",
           f"verdict(ranks, ranks) gave {got!r}: nothing flipped, so \"no real change\".", see=NOISE)
    deep = dict(before, q1=6, q2=7, q3=8, q4=9, q5=10, q6=6)
    got = run(s, "verdict", before, deep, task="Task 2", see=TASK2)
    expect(got == "no real change",
           f"verdict() gave {got!r} for 6 cases that moved from not found to ranks 6 to 10. At "
           "recall@5 none of them is found, so nothing flipped. Compare with found(ranks, k), "
           "which counts only ranks <= k.", see=NOISE)
    got = run(s, "verdict", before, deep, 10, task="Task 2", see=TASK2)
    expect(got == "beats the noise",
           f"verdict(before, after, 10) gave {got!r}: at recall@10, those 6 cases are all fixed. "
           "Use the parameter k: found(before, k), found(after, k).", see=NOISE)


def test_experiments_are_recorded():
    """results.json records the three word settings, with their verdicts"""
    solution()
    log = check_experiments(2, TASK2)
    base = log["dev"]["baseline"]["ranks"]
    every = [lesson for lesson in lessons()]
    for name, (size, overlap) in zip(EXPERIMENTS[2], [(100, 0), (100, 25), (200, 50)]):
        count = sum(len(ref_words(lesson, size, overlap)) for lesson in every)
        check_entry(name, log["dev"][name], DEV_IDS, TASK2, before=base, chunks=count)
