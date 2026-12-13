"""Chunk whole lessons"""

from _checks import (
    CHUNKING, RANKING, TASK3, call_learner, check_pairs, explain_chunk_texts, explain_crash,
    expect_metadata, get_chunks, get_function, get_model, learner_embed, solution,
)

from course.embeddings import load_corpus
from course.testing import fail


def paragraph(letter, length):
    """A paragraph of exactly `length` characters: words of the letter, ending in a full stop."""
    words = (letter * 9 + " ") * (length // 10 + 1)
    return words[:length - 1] + "."


def lesson_of(*paragraphs, slug="sample"):
    return {"slug": slug, "title": "A sample lesson", "track": "Samples",
            "text": "\n\n".join(paragraphs)}


def expect_texts(module, lesson, want, why, max_chars=None):
    shown = f"chunk_lesson(lesson" + (f", max_chars={max_chars})" if max_chars else ")")
    got = get_chunks(module, lesson, max_chars)
    expect_metadata(shown, got, lesson)
    texts = [chunk["text"] for chunk in got]
    if texts != want:
        sizes = [len(t) for t in texts]
        fail(f"For a lesson whose paragraphs are {[len(p) for p in lesson['text'].split(chr(10) * 2)]} "
             f"characters long, {shown} gave chunks of {sizes} characters, but it should give "
             f"{[len(t) for t in want]}: {why}", see=CHUNKING)


def test_chunks_are_dictionaries():
    """each chunk is a dictionary with id, lesson, title, track and text"""
    module = solution()
    lesson = load_corpus()[2]  # git-undo
    got = get_chunks(module, lesson)
    if not got:
        fail("chunk_lesson(lesson) gave back an empty list for the git-undo lesson.", see=CHUNKING)
    expect_metadata("chunk_lesson(lesson)", got, lesson)


def test_paragraphs_are_packed_and_never_cut():
    """whole paragraphs are packed up to 800 characters, and a long one is never cut"""
    module = solution()
    p300a, p300b, p300c = paragraph("a", 300), paragraph("b", 300), paragraph("c", 300)
    expect_texts(module, lesson_of(p300a, p300b, p300c), [p300a + "\n\n" + p300b, p300c],
                 "two paragraphs fit in one chunk (300 + 2 + 300 = 602), and a third would take it "
                 "to 904, past 800, so it starts the next chunk.")
    p399, p399b = paragraph("d", 399), paragraph("e", 399)
    expect_texts(module, lesson_of(p399, p399b), [p399 + "\n\n" + p399b],
                 "399 + 2 + 399 is exactly 800, and that's allowed: start a new chunk only when "
                 "it would be MORE than 800.")
    p1000 = paragraph("f", 1000)
    p100a, p100b = paragraph("g", 100), paragraph("h", 100)
    expect_texts(module, lesson_of(p100a, p1000, p100b), [p100a, p1000, p100b],
                 "a paragraph longer than 800 is a chunk on its own, never cut in two.")
    expect_texts(module, lesson_of(p300a, p300b, p300c), [p300a, p300b, p300c],
                 "with max_chars=500, no two of these paragraphs fit together. Use the parameter "
                 "max_chars, not 800 or MAX_CHARS.", max_chars=500)


def test_every_lesson_chunks_as_the_contract_says():
    """every lesson in the course's corpus gives the expected chunks: 256 in all"""
    module = solution()
    total = 0
    for lesson in load_corpus():
        got = get_chunks(module, lesson)
        shown = f"chunk_lesson({lesson['slug']!r} lesson)"
        expect_metadata(shown, got, lesson)
        explain_chunk_texts(shown, lesson, [chunk["text"] for chunk in got])
        total += len(got)
    if total != 256:
        fail(f"The 8 lessons gave {total} chunks in all, but they should give 256.", see=CHUNKING)


def test_search_one_lesson():
    """search() over the git-undo lesson's chunks finds the ones about cherry-pick"""
    module = solution()
    get_model(module)
    lesson = load_corpus()[2]  # git-undo: 21 chunks
    chunks = get_chunks(module, lesson)
    expect_metadata("chunk_lesson(lesson)", chunks, lesson)  # wrong ids first, not "same row"
    vectors = learner_embed(module, [chunk["text"] for chunk in chunks], see=TASK3)
    search = get_function(module, "search")
    what = "search(\"What does git cherry-pick do?\", chunks, vectors)"
    got, error = call_learner(what, search, "What does git cherry-pick do?", chunks, vectors)
    if error is not None:
        explain_crash(what, error, RANKING)
    pairs = check_pairs(what, got, chunks, 3, RANKING)
    top_two = {cid for _, cid in pairs[:2]}
    if top_two != {"git-undo#5", "git-undo#6"}:
        fail(f"{what} found {[cid for _, cid in pairs]} first, but git-undo#5 and git-undo#6, the "
             "chunks that explain cherry-pick, should come first. Check that each chunk's vector "
             "is in the same row as the chunk: embed([chunk[\"text\"] for chunk in chunks]).",
             see=TASK3)
