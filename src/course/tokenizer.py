"""The course's tokenizer: SmolLM2-135M's, shipped with the course, so it works offline.

    from course.tokenizer import load_tokenizer, count_tokens

    tok = load_tokenizer()                   # a tokenizers.Tokenizer
    tok.encode("Hello, world!").tokens       # ['Hello', ',', 'Ġworld', '!']
    count_tokens("Hello, world!")            # 4

It reads src/course/data/smollm2-135m-tokenizer.json (source, revision and licence in
src/course/data/README.md) and never touches the network.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

TOKENIZER_FILE = Path(__file__).resolve().parent / "data" / "smollm2-135m-tokenizer.json"


@lru_cache(maxsize=1)
def load_tokenizer():
    """SmolLM2-135M's tokenizer, as a `tokenizers.Tokenizer`, loaded from the course's own copy."""
    try:
        from tokenizers import Tokenizer
    except ImportError:
        raise RuntimeError("The tokenizers package isn't installed. In the course folder, run "
                           "`uv sync`, then try again.") from None
    if not TOKENIZER_FILE.is_file():
        raise RuntimeError(f"The course's tokenizer file is missing: {TOKENIZER_FILE}. Restore it "
                           "with `git checkout -- src/course/data`, or run `uv run course upgrade`.")
    return Tokenizer.from_file(str(TOKENIZER_FILE))


def count_tokens(text: str) -> int:
    """How many tokens `text` is, by SmolLM2-135M's tokenizer (no special tokens added)."""
    return len(load_tokenizer().encode(text, add_special_tokens=False).ids)
