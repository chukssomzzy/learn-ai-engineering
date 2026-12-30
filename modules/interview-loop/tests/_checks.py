"""Shared helpers for interview-loop's task checks (not a test file itself).

Every deliverable (map.md, portfolio.md, stories.md, pitch.md, and the optional questions.md,
posting2.md, map2.md and gaps.md) is read from the learner's working copy, work/interview-loop/:
a draft in progress doesn't need a commit yet. What a deliverable POINTS AT -- an evidence path,
a link, the file a deep-dive names, llm-capstone's baseline.json -- is checked against the
learner's COMMITTED repo (git show HEAD:...), because that's the point of a portfolio: real,
already-shipped work, not an uncommitted promise. Task 5's screen.jsonl and live_run.json are the
exception every live task follows: committed only (course.testing.expect_live_run).

A path or file this module can't reach at all -- code on another host, a capstone never built --
has one escape hatch, everywhere it's asked for: a public https:// link, accepted on trust (this
module can't fetch it to check), as long as something from your own committed work still backs it
up where the task asks for a number.

This module never runs or imports the learner's earlier code: every check here only reads text
and JSON files, at HEAD or on disk.
"""

from __future__ import annotations

import json
import posixpath
import re
import subprocess

from course.config import load_curriculum
from course.testing import fail, work_dir, work_root

SLUG = "interview-loop"

LOOP = "lesson.md#the-loop"
POSTING = "lesson.md#reading-a-posting"
PORTFOLIO = "lesson.md#the-portfolio"
STORIES = "lesson.md#stories"
PITCH = "lesson.md#the-60-second-introduction"
TASK1 = "lesson.md#task-1-map-a-posting"
TASK2 = "lesson.md#task-2-portfolio-readme"
TASK3 = "lesson.md#task-3-stories"
TASK4 = "lesson.md#task-4-your-introduction"
TASK5 = "lesson.md#task-5-run-it-on-a-real-model"
TASK6 = "lesson.md#task-6-questions-you-ask-them"
TASK7 = "lesson.md#task-7-a-second-posting"

CAPSTONE_SLUGS = {"Git capstone": "git-capstone", "Python capstone": "python-capstone",
                  "LLM capstone": "llm-capstone"}
PARTS = ("Problem", "What I built", "A number I measured", "Trade-off", "What I'd do next")
PORTFOLIO_WORD_LIMIT = 150
STAR = ("Situation", "Task", "Action", "Result")
DEEP_DIVE = ("Decision", "Alternative", "Number", "What I'd change")
STORY_WORD_LIMIT = 250
MIN_PART_WORDS = 3  # catches a template's "..." left where a real sentence belongs
PITCH_MIN, PITCH_MAX = 120, 170
CATEGORIES = ("team", "evals", "on-call", "success")
CATEGORY_LABEL = {"team": "team", "evals": "evals", "on-call": "on-call",
                  "success": "how success is measured"}


# ---------------------------------------------------------------------------------------------
# Reading the learner's work: on disk (drafts) and at HEAD (committed evidence)


def read(name: str) -> str | None:
    """work/interview-loop/<name>, from the learner's disk. utf-8-sig: an editor that writes a
    byte-order mark at the top of the file shouldn't put it in front of your first word."""
    path = work_dir() / name
    return path.read_text(encoding="utf-8-sig") if path.is_file() else None


def require(name: str, see: str) -> str:
    text = read(name)
    if text is None:
        fail(f"I can't find work/{SLUG}/{name} yet. Write it, following the task's template in "
             "the lesson.", see=see)
    return text


def committed_path(rel: str) -> bool:
    """Whether rel (repo-root-relative, e.g. "work/llm-capstone/pipeline.py") is a real FILE
    (not a directory) in the learner's committed repo, at HEAD."""
    r = subprocess.run(["git", "cat-file", "-t", f"HEAD:{rel}"], cwd=work_root(),
                       capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip() == "blob"


def committed_entry(rel: str) -> bool:
    """Whether rel is ANY committed entry at HEAD -- a file, or a folder (a link can resolve to
    a directory listing on GitHub too, unlike a piece of evidence, which must be one file)."""
    r = subprocess.run(["git", "cat-file", "-e", f"HEAD:{rel}"], cwd=work_root(),
                       capture_output=True)
    return r.returncode == 0


def committed_text(rel: str) -> str | None:
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=work_root(), capture_output=True,
                       text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


def committed_json_paths() -> list[str]:
    """Every .json file committed anywhere under work/, at HEAD, except live_run.json (every
    live task's own call record, never a capstone's evidence)."""
    r = subprocess.run(["git", "ls-tree", "-r", "--name-only", "HEAD", "work/"],
                       cwd=work_root(), capture_output=True, text=True)
    return [p for p in r.stdout.splitlines()
           if p.endswith(".json") and p.rsplit("/", 1)[-1] != "live_run.json"]


def curriculum_slugs() -> set[str]:
    return {m.slug for m in load_curriculum(work_root())}


def is_public_url(target: str) -> bool:
    """Whether target is a public https:// link: this module's one escape hatch for evidence it
    can't reach (another host, a capstone never built). Accepted on trust, never fetched."""
    return target.strip().startswith("https://")


# ---------------------------------------------------------------------------------------------
# Task 5: the transcript, and comparing it with its own live_run.json record


def transcript_lines(name: str = "screen.jsonl", see: str | None = None) -> list[dict]:
    """The learner's committed work/interview-loop/<name>, as a transcript interviewer.py wrote."""
    rel = f"work/{SLUG}/{name}"
    text = committed_text(rel)
    if text is None:
        on_disk = (work_dir() / name).is_file()
        fail(f"{rel} isn't committed yet." + (
            " It's on your disk: git add it, commit and push."
            if on_disk else
            " Run `uv run course live interview-loop`, answer the three questions, then commit "
            f"the {name} it writes."), see=see)
    try:
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    except ValueError:
        fail(f"The committed {rel} isn't valid JSON Lines (was it edited by hand?). Run the live "
             "command again and commit the new file.", see=see)


def reply_matches_preview(text: str, preview: str) -> bool:
    """Whether `text` (a transcript line's own reply, exactly as it came back) is what live_run
    .json's `preview` -- its masked prefix -- would come from. *** stands for whatever course
    .live's masking replaced there: a key-like pattern, or the literal key from .env, which a
    checker can never know, so can never mask the same way (course.live._scrub does both; this
    only ever sees the first kind). So *** matches any text here, not exactly three characters,
    and a span either side of it still has to appear, in order, for a match."""
    if not preview:
        return True
    pattern = r"(?:.*?)".join(re.escape(part) for part in preview.split("***"))
    return re.match(pattern, text, re.DOTALL) is not None


# ---------------------------------------------------------------------------------------------
# Markdown: headings, sections, tables, links


def sections(text: str) -> dict[str, list[str]]:
    """{"## heading", as written: its body lines} for every top-level heading in text."""
    out, name = {}, None
    for line in text.splitlines():
        heading = re.match(r"^##\s+(.+?)\s*$", line)
        if heading:
            name = heading.group(1).strip()
            out[name] = []
        elif name is not None:
            out[name].append(line)
    return out


def subsections(lines: list[str]) -> dict[str, list[str]]:
    """{"### heading": its body lines} within one top-level section's body."""
    out, name = {}, None
    for line in lines:
        heading = re.match(r"^###\s+(.+?)\s*$", line)
        if heading:
            name = heading.group(1).strip()
            out[name] = []
        elif name is not None:
            out[name].append(line)
    return out


def canonicalize(found: dict[str, list[str]], names: tuple[str, ...]) -> dict[str, list[str]]:
    """found, re-keyed to names' own spelling wherever a heading matches one case-insensitively
    (so **What I Built:** or "### action" still land under the caller's own canonical key).
    A name with no match in found is left out, not a KeyError: the caller decides what's missing."""
    by_lower = {k.lower(): v for k, v in found.items()}
    return {n: by_lower[n.lower()] for n in names if n.lower() in by_lower}


def require_sections(text: str, names: tuple[str, ...], file: str, see: str,
                     label: str = "##") -> dict[str, list[str]]:
    """{name: its body lines}, matched case-insensitively, for every name in `names`; fails here,
    naming the first missing one, if any top-level heading isn't in text."""
    canon = canonicalize(sections(text), names)
    missing = [n for n in names if n not in canon]
    if missing:
        fail(f"{file} has no \"{label} {missing[0]}\" section. Keep them all, exactly as the "
             f"template has them: {', '.join(f'{label} {n}' for n in names)}.", see=see)
    return canon


def word_count(lines: list[str]) -> int:
    return len(" ".join(lines).split())


_SEPARATOR = re.compile(r"^:?-{3,}:?$")


def _table_cells(line: str) -> list[str] | None:
    """One Markdown table row's cells; None if `line` isn't a table row (no | at all). Leading
    and trailing | are optional, as GitHub Flavored Markdown allows."""
    line = line.strip()
    if "|" not in line:
        return None
    inner = line[1:] if line.startswith("|") else line
    if inner.endswith("|"):
        inner = inner[:-1]
    return [c.strip() for c in inner.split("|")]


def table_rows(text: str) -> list[list[str] | None]:
    """Every row of a Markdown table in text, as cells, in order, leading/trailing | optional.
    A |---|-style separator row is `None` here (still a row, so its position marks where the
    header ends), not silently dropped."""
    rows = []
    for line in text.splitlines():
        cells = _table_cells(line)
        if cells is None:
            continue
        rows.append(None if cells and all(_SEPARATOR.match(c) for c in cells) else cells)
    return rows


def table_data_rows(text: str) -> list[list[str]]:
    """A table's data rows only. The header -- whatever it says -- and the line of dashes under
    it are found by position (right before, and at, the first separator row), not by guessing
    from the header's wording. A table with no separator (malformed) is assumed to have one
    header row, the first."""
    rows = table_rows(text)
    for i, row in enumerate(rows):
        if row is None:
            return [r for r in rows[i + 1:] if r is not None]
    return rows[1:] if rows else rows


_LINK = re.compile(r"\]\(\s*(\S+?)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)")


def links_in(text: str) -> list[str]:
    """Every markdown link's target: [text](target) or [text](target "title")."""
    return _LINK.findall(text)


def _link_candidates(target: str) -> list[str]:
    """Every repo-root-relative path `target` could plausibly mean, from how GitHub itself
    would resolve it: relative to the file it's written in (work/interview-loop/), a leading-/
    repo-root form with the slash dropped, and -- so a path written the older, repo-root-literal
    way (as the lesson used to show it) doesn't suddenly start failing -- that literal path too."""
    if target.startswith("/"):
        return [target.lstrip("/")]
    candidates = [posixpath.normpath(f"work/{SLUG}/{target}")]
    if target not in candidates:
        candidates.append(target)
    return candidates


def broken_links(text: str) -> list[str]:
    """Links in text that don't resolve: not a file at HEAD under any path GitHub would read
    that link as (see _link_candidates), and not a public https:// link (unverified, on trust;
    never fetched)."""
    broken = []
    for target in links_in(text):
        target = target.split("#", 1)[0].strip()
        if not target or is_public_url(target) or target.startswith("http://"):
            continue
        if not any(committed_entry(c) for c in _link_candidates(target)):
            broken.append(target)
    return broken


LINK_CONVENTION = ("a path GitHub itself resolves: relative to work/interview-loop/ (like "
                   "../llm-capstone/pipeline.py), or from the repo's root with a leading / "
                   "(like /work/llm-capstone/pipeline.py)")


def labelled_parts(lines: list[str], parts: tuple[str, ...], section: str) -> dict[str, str]:
    """{part: its text} for **Part:** labels inside lines, in whatever order they appear
    (matched case-insensitively, but always keyed by `parts`' own spelling, so a caller's
    `result[part]` never misses just because the learner wrote **What I Built:**).
    Every part in `parts` must be present in `section`; a missing one fails right here, naming
    both the section and the part."""
    text = "\n".join(lines)
    canonical = {p.lower(): p for p in parts}
    alts = "|".join(re.escape(p) for p in parts)
    pattern = re.compile(r"\*\*(" + alts + r"):\*\*", re.IGNORECASE)
    matches = list(pattern.finditer(text))
    have = {m.group(1).lower() for m in matches}
    missing = [p for p in parts if p.lower() not in have]
    if missing:
        fail(f"\"## {section}\" is missing its **{missing[0]}:** part. Keep all five labels, "
             "each on its own: " + ", ".join(f"**{p}:**" for p in parts) + ".", see=PORTFOLIO)
    result = {}
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        result[canonical[m.group(1).lower()]] = text[start:end].strip()
    return result


# ---------------------------------------------------------------------------------------------
# Task 2: a number from the learner's own committed work


def number_strings(value) -> set[str]:
    """Plausible ways a number from JSON would be written in prose: the exact decimal, rounded
    to 1 and 2 places, and as a percentage, padded (82.0%) and trimmed (82%), at 0-2dp (0.9375
    is "93.75%" too). A bare "0", "1", "0.0" or "1.0" is excluded: each is too common, in any
    text (a version number, a list item, a plain old "1"), to mean anything on its own; "0%" and
    "100%" are kept, since those are real, specific scores a learner can quote."""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return set()
    forms = {str(value)}
    if isinstance(value, float):
        forms |= {f"{value:.1f}", f"{value:.2f}".rstrip("0").rstrip(".")}
    pct = value * 100 if -1 <= value <= 1 else value
    for n in (0, 1, 2):
        forms.add(f"{round(pct, n):.{n}f}%")
        forms.add(f"{round(pct, n):g}%")
    return {f for f in forms if f not in ("", "0", "1", "0.0", "1.0")}


def numbers_in_json(data) -> set:
    """Every number JSON holds, walking lists and dicts."""
    found = set()
    if isinstance(data, dict):
        for value in data.values():
            found |= numbers_in_json(value)
    elif isinstance(data, list):
        for value in data:
            found |= numbers_in_json(value)
    elif isinstance(data, (int, float)) and not isinstance(data, bool):
        found.add(data)
    return found


def _names_number(text: str, form: str) -> bool:
    """Whether `form` (e.g. "0.92" or "82%") is in text as that whole number: not as part of a
    longer one ("0.92" doesn't match inside "10.92"), and not as part of a dotted version
    ("1.0" doesn't match inside "v1.0.0" or "Python 3.1.0")."""
    return re.search(rf"(?<![\d.]){re.escape(form)}(?!\d)(?!\.\d)", text) is not None


def number_in_text(text: str, value) -> bool:
    """Whether `text` quotes `value` (an int or float from JSON) in some plausible prose form."""
    return any(_names_number(text, form) for form in number_strings(value))


def quotes_a_committed_number(text: str) -> tuple[bool, str | None]:
    """Whether `text` quotes a number from some committed work/**/*.json, and from where."""
    for path in committed_json_paths():
        raw = committed_text(path)
        try:
            data = json.loads(raw) if raw is not None else None
        except ValueError:
            continue
        for value in numbers_in_json(data):
            if number_in_text(text, value):
                return True, path
    return False, None
