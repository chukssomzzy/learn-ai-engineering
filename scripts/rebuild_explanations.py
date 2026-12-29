"""Regenerate every quiz question's encrypted `explain` tokens from answers.local.toml.

Plaintext explanations never live in the repo (AUTHORING.md, "Explanations"): an author
writes them once, on their own machine, in the git-ignored answers.local.toml:

    [<slug>.explain]
    q_rag_014 = [["a,c", "Count the questions that flipped each way, since ..."]]

Each pair is [accepted answer, explanation text]. For a `multi` question the accepted answer
is the normalised *combination*, e.g. "a,c" (quiz.normalise("multi", ...) joins the chosen
letters, sorted, with commas) - not one entry per letter. For `choice`/`token`, where several
distinct answers can each be independently correct, list one pair per accepted answer. Run
after editing explanations there:

    uv run python scripts/rebuild_explanations.py

This rewrites only the `explain:` block of each touched question, in place - never the whole
file through `yaml.safe_dump`, which would reformat every question and drop comments (S6).
An answer whose text hasn't changed keeps its existing token (encryption has a random nonce,
so re-encrypting unconditionally would churn the diff on every run for nothing). Exits
non-zero (naming each one) if a qid in answers.local.toml doesn't exist, doesn't hash to one
of its accepted answers, or has no `answers:` field to anchor on - never a silent partial
write.
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]

# Top-level questions are a flat YAML list of `- id: ...` items, indented or not (a real
# module's `- id:` sits at column 0; AUTHORING.md's own bank template indents it under
# `questions:`): splitting right before each one isolates a single question's exact text, so
# editing it never touches any other question or the file's header/comments.
_QUESTION_RE = re.compile(r"(?m)^(?=[ \t]*- id: )")
_ID_RE = re.compile(r"(?m)^[ \t]*- id: (\S+)")


def _field_span(block: str, key: str) -> tuple[int, int, str] | None:
    """`key`'s value span in a question's text, flow (`key: [a, b]`) or block (`key:\\n  -
    a\\n  - b`) style - quiz.yaml uses block for `answers:`/`explain:`, AUTHORING.md's own
    template shows both. None if `key:` isn't there at all."""
    m = re.search(rf"(?m)^([ \t]*){re.escape(key)}: *\[.*\]\s*\n", block)
    if m:
        return m.start(), m.end(), m.group(1)
    m = re.search(rf"(?m)^([ \t]*){re.escape(key)}:\s*\n((?:\1- .*\n)+)", block)
    if m:
        return m.start(), m.end(), m.group(1)
    return None


def _explain_block(indent: str, tokens: list[str]) -> str:
    return f"{indent}explain:\n" + "".join(f"{indent}- {t}\n" for t in tokens)


def _rewrite_question_block(block: str, tokens: list[str]) -> str | None:
    """Replace an existing `explain:` block in place, or insert a new one right after
    `answers:` (AUTHORING.md's own field order), touching nothing else in the question. None:
    no `answers:` field to anchor on (a malformed question)."""
    answers = _field_span(block, "answers")
    if answers is None:
        return None
    _, answers_end, indent = answers
    new_block = _explain_block(indent, tokens)
    existing = _field_span(block, "explain")
    if existing:
        start, end, _ = existing
        return block[:start] + new_block + block[end:]
    return block[:answers_end] + new_block + block[answers_end:]


def main() -> int:
    keys_path = REPO / "answers.local.toml"
    if not keys_path.is_file():
        print("No answers.local.toml here: nothing to rebuild (it's an authors'-machine-only file).")
        return 0

    sys.path.insert(0, str(REPO / "src"))
    from course import quiz

    keys = tomllib.loads(keys_path.read_text())
    changed = []
    problems = []
    for slug, data in keys.items():
        explain = data.get("explain")
        if not explain:
            continue
        path = REPO / "modules" / slug / "quiz.yaml"
        if not path.is_file():
            problems.append(f"{slug}: no modules/{slug}/quiz.yaml")
            continue
        text = path.read_text()
        by_id = {q["id"]: q for q in yaml.safe_load(text).get("questions", [])}
        parts = _QUESTION_RE.split(text)  # parts[0]: everything before the first question
        # Which part index each qid's block lives in, so every TOML entry - not just every
        # block the file happens to have - is checked: a qid in answers.local.toml that
        # matches no block at all must be reported, not silently skipped.
        block_index = {_ID_RE.match(parts[i]).group(1): i for i in range(1, len(parts))}
        touched = False
        for qid, pairs in explain.items():
            q = by_id.get(qid)
            if qid not in block_index or not q:
                problems.append(f"{slug}: no question {qid}")
                continue
            existing_tokens = q.get("explain") or []
            tokens = []
            for answer, text_ in pairs:
                norm = quiz.normalise(q["type"], answer)
                h = quiz.answer_hash(q["salt"], q["id"], norm)
                if h not in q["answers"]:
                    problems.append(f"{slug}.{qid}: {answer!r} doesn't hash to one of this question's accepted answers")
                    tokens = None
                    break
                # Encryption has a random nonce (S8), so re-encrypting an unchanged
                # explanation would still churn the diff every run. Keep whichever existing
                # token already decrypts to this exact text, instead of writing a fresh one.
                reused = next(
                    (tok for tok in existing_tokens if quiz.explanation({**q, "explain": [tok]}, answer) == text_),
                    None,
                )
                tokens.append(reused if reused is not None else quiz.encrypt_explanation(q["salt"], q["id"], norm, text_))
            if tokens is None:
                continue
            i = block_index[qid]
            rewritten = _rewrite_question_block(parts[i], tokens)
            if rewritten is None:
                problems.append(f"{slug}.{qid}: couldn't find an `answers:` field to anchor on")
                continue
            parts[i] = rewritten
            touched = True
        if touched:
            path.write_text("".join(parts))
            changed.append(slug)
    print(f"Rebuilt explanations for: {', '.join(changed) if changed else '(none)'}")
    if problems:
        print("Problems (nothing written for these):")
        for p in problems:
            print(f"  ! {p}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
