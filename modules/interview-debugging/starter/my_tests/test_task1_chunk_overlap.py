"""Given: Task 1's regression test. It already fails on the desk you were given -- that's the
point. Fix desk/retrieval.py's chunk_text() until this test, and the rest of your own tests,
pass: `uv run pytest work/interview-debugging`.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so `import desk...` resolves

from desk.retrieval import chunk_text  # noqa: E402


def test_chunking_loses_no_words():
    text = " ".join(f"word{i}" for i in range(1, 221))  # 220 words, none repeated
    chunks = chunk_text(text, max_words=80, overlap=20)
    assert len(chunks) > 1, "a 220-word text at 80 words a chunk should split into more than one"
    rebuilt = [chunks[0]]
    for chunk in chunks[1:]:
        # Each later chunk should repeat the previous chunk's last 20 words, then carry on:
        # dropping those 20 words should rebuild the original text with nothing missing.
        rebuilt.append(" ".join(chunk.split()[20:]))
    assert " ".join(rebuilt) == text
