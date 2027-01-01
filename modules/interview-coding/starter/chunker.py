"""Task 7 (optional): a chunker.

Your RAG capstone's chunker packs paragraphs; a screen usually asks for something closer to how
real pipelines chunk prose: by sentence, measured in real tokens (course.tokenizer), with overlap
so a fact split across a boundary still survives in one chunk or the other.

Check your work with: uv run course check interview-coding
"""

from course.tokenizer import count_tokens  # count_tokens(text) -> int, see Task 7's lesson section


def chunk(text: str, max_tokens: int, overlap: int) -> list[dict]:
    """Split `text` into chunks of at most `max_tokens` tokens each (overlap included), measured
    with count_tokens(). Returns a list of {"text": str, "overlap": int} dicts: `overlap` is how
    many of this chunk's own leading characters repeat the end of the chunk before it (0 for the
    first chunk, and for a lone chunk).

    - Prefers sentence boundaries: a chunk never splits a sentence if a whole sentence still fits.
    - A single sentence longer than max_tokens is hard-split (never left whole, never dropped).
      The one exception to the max_tokens promise: a single CHARACTER that alone costs more
      tokens than max_tokens (a rare, heavy emoji is the realistic case) is kept whole anyway --
      splitting a character isn't possible without corrupting it -- so it may be the only thing
      in its chunk, on its own, even though that one chunk then exceeds max_tokens by itself.
    - overlap must be smaller than max_tokens: a ValueError, not a chunk that's all overlap.
    - No text lost: joining the chunks, with each one after the first stripped of its own
      `overlap` leading characters, rebuilds `text` exactly:

        chunks[0]["text"] + "".join(c["text"][c["overlap"]:] for c in chunks[1:]) == text
    """
    raise NotImplementedError
