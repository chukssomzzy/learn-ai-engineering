"""Shared helpers for interview-design's task checks (not a test file itself).

Every deliverable (questions.md, design.md, design2.md, tradeoff.md, bad_day.md) is read from
the learner's working copy, work/interview-design/: a draft in progress doesn't need a commit
yet. estimates.py is loaded and CALLED (this module's own code, not an earlier module's: the
batch-5 "never run or import the learner's earlier code" rule is about OTHER modules).
Task 5's review.jsonl and live_run.json are the exception every live task follows: committed
only (course.testing.expect_live_run).

This module never runs or imports code from any module but its own.
"""

from __future__ import annotations

import re
import subprocess
import sys

import json

from course.testing import expect, fail, load_solution, module_dir, work_dir, work_root

SLUG = "interview-design"

STEPS = "lesson.md#the-7-steps"
NUMBERS = "lesson.md#numbers-to-know"
DESIGNS = "lesson.md#the-standard-designs"
PROBE = "lesson.md#what-interviewers-probe"
CUSTOMER = "lesson.md#the-customer-version"
SCALE = "lesson.md#classic-scale-pieces"
TASK1 = "lesson.md#task-1-clarify"
TASK2 = "lesson.md#task-2-estimate"
TASK3 = "lesson.md#task-3-the-design-doc"
TASK4 = "lesson.md#task-4-defend-a-trade-off"
TASK5 = "lesson.md#task-5-run-it-on-a-real-model"
TASK6 = "lesson.md#task-6-a-second-prompt"
TASK7 = "lesson.md#task-7-the-bad-day"

CATEGORIES = ("users", "scale", "latency", "quality bar", "data", "safety", "cost",
             "integrations")
DESIGN_SECTIONS = ["Requirements", "Estimates", "Architecture", "Data and retrieval", "Models",
                   "Evals", "Failure modes", "Cost", "Security", "Rollout", "What I'd cut"]
SECTION_WORD_LIMIT = 300
MIN_FAILURE_ROWS = 5
METRIC_WORDS = ("recall@", "recall at", "precision", "nDCG", "MRR", "faithfulness", "pass^k",
                "pass@", "accuracy", "F1", "exact match", "BLEU", "grounded",
                "hallucination rate", "deflection rate")
TOTAL_ROW = re.compile(r"^\W*(total|sum)\b", re.IGNORECASE)

_APOS = str.maketrans({"\u2019": "'", "\u2018": "'"})  # a curly apostrophe reads as a straight one


# ---------------------------------------------------------------------------------------------
# Reading the learner's work, and estimates.py


def read(name: str) -> str | None:
    """work/interview-design/<name>, from the learner's disk. utf-8-sig strips a BOM some
    editors add; .translate(_APOS) means "What I'd cut" matches however the apostrophe was typed."""
    path = work_dir() / name
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8-sig").translate(_APOS)


def require(name: str, see: str) -> str:
    text = read(name)
    if text is None:
        fail(f"I can't find work/{SLUG}/{name} yet. Write it, following the task's template in "
             "the lesson.", see=see)
    return text


def estimates_module():
    """work/interview-design/estimates.py, imported fresh."""
    return load_solution("estimates.py")


def call_estimates(module, name: str, see: str = TASK2, **kwargs):
    """module.<name>(**kwargs), with a kind failure if it's missing or still unwritten."""
    func = getattr(module, name, None)
    if func is None:
        fail(f"Your estimates.py has no {name}() function. Keep the `def {name}(` line from "
             "the starter.", see=see)
    try:
        return func(**kwargs)
    except NotImplementedError:
        fail(f"estimates.py's {name}() still has `raise NotImplementedError`: write it, "
             f"following its docstring.", see=TASK2)
    except TypeError as exc:
        fail(f"Calling {name}(...) crashed: {exc}. Keep its parameters exactly as the starter "
             "has them (the same keyword names).", see=TASK2)


def rendered_estimates_table() -> dict:
    """render_estimates.py's own Estimates table (see tables_in), run against the learner's
    estimates.py from the PRISTINE copy in modules/interview-design/starter/ (never the
    learner's own, possibly edited, copy in work/), with the learner's work/ folder as the
    current directory so `import estimates` finds their file. `-c <source>` (not a script path)
    means Python looks for `estimates` on the current directory, not next to the pristine
    script. Only the table's own "|" lines are kept, so a stray print() elsewhere in the
    learner's estimates.py can't break the comparison."""
    source = (module_dir() / "starter" / "render_estimates.py").read_text(encoding="utf-8")
    r = subprocess.run([sys.executable, "-c", source], cwd=work_dir(), capture_output=True,
                       text=True, timeout=30)
    if r.returncode != 0:
        fail(f"Running render_estimates.py against your estimates.py failed:\n{r.stderr[-1500:]}",
             see=TASK2)
    tables = tables_in(r.stdout)
    if not tables:
        fail("render_estimates.py printed no table against your estimates.py. Check it still "
             "prints the Estimates table, unchanged.", see=TASK2)
    return tables[0]


def _norm_cell(cell: str) -> str:
    return re.sub(r"\s+", " ", cell.strip())


def tables_equal(expected: dict, got: dict) -> bool:
    """Whether two tables (see tables_in) hold the same cells, label to value, once each cell's
    own whitespace is normalised -- not byte for byte, so column padding, or a fence around the
    table, doesn't matter."""
    def rows(t):
        return [[_norm_cell(c) for c in row] for row in ([t["header"]] + t["rows"])]
    return rows(expected) == rows(got)


def baseline_cost_per_1000(module) -> float:
    """Your own design's cost per 1,000 requests, from estimates.py's own ASSUMPTIONS."""
    a = getattr(module, "ASSUMPTIONS", None)
    if not isinstance(a, dict) or not a.get("requests_per_day"):
        fail("estimates.py's ASSUMPTIONS still has placeholder (0) values. Fill it in with your "
             "own numbers from Task 1's questions.md before Task 4.", see=TASK2)
    try:
        tpr = call_estimates(module, "tokens_per_request",
                             system_prompt_tokens=a["system_prompt_tokens"],
                             question_tokens=a["question_tokens"],
                             history_tokens=a["history_tokens"],
                             chunks_per_request=a["chunks_per_request"],
                             tokens_per_chunk=a["tokens_per_chunk"],
                             output_tokens=a["output_tokens"])
        cost = call_estimates(module, "daily_cost", requests_per_day=a["requests_per_day"],
                              input_tokens=tpr["input"], output_tokens=tpr["output"],
                              price_input_per_million_usd=a["price_input_per_million_usd"],
                              price_output_per_million_usd=a["price_output_per_million_usd"])
    except (KeyError, TypeError) as exc:
        fail(f"Computing your own cost from estimates.py's ASSUMPTIONS failed: {exc}. Check "
             "every key Task 2's starter gives you is still in ASSUMPTIONS.", see=TASK2)
    return cost / a["requests_per_day"] * 1000


# ---------------------------------------------------------------------------------------------
# Markdown: fences, headings, sections, tables


def _is_fence_line(line: str) -> bool:
    return bool(re.match(r"^(`{3,}|~{3,})", line.strip()))


def strip_fences(text: str) -> str:
    """text with every fenced code block's lines blanked out: headings, word counts and tables
    never look inside a fence (an ASCII diagram is full of | and # that aren't either)."""
    out, fence = [], False
    for line in text.splitlines():
        if _is_fence_line(line):
            fence = not fence
            out.append("")
            continue
        out.append("" if fence else line)
    return "\n".join(out)


def has_fence(lines: list[str]) -> bool:
    return any(_is_fence_line(line) for line in lines)


def sections(text: str) -> dict[str, list[str]]:
    """{"## heading", as written: its body lines} for every top-level heading. Headings are
    only recognised outside a fenced block; a section's body keeps its fences, so has_fence()
    can still find a diagram inside it."""
    out, name, fence = {}, None, False
    for line in text.splitlines():
        if _is_fence_line(line):
            fence = not fence
            if name is not None:
                out[name].append(line)
            continue
        heading = None if fence else re.match(r"^##\s+(.+?)\s*$", line)
        if heading:
            name = heading.group(1).strip()
            out[name] = []
        elif name is not None:
            out[name].append(line)
    return out


def canonicalize(found: dict[str, list[str]], names: tuple[str, ...]) -> dict[str, list[str]]:
    by_lower = {k.lower(): v for k, v in found.items()}
    return {n: by_lower[n.lower()] for n in names if n.lower() in by_lower}


def require_sections(text: str, names, file: str, see: str) -> dict[str, list[str]]:
    canon = canonicalize(sections(text), tuple(names))
    missing = [n for n in names if n not in canon]
    if missing:
        fail(f"{file} has no \"## {missing[0]}\" section. Keep them all, exactly as the lesson "
             f"lists them: {', '.join(f'## {n}' for n in names)}.", see=see)
    return canon


def section_starting_with(text: str, prefix: str):
    """(the full heading, its body lines) for the first ## heading starting with `prefix`
    (case-insensitive) -- for "Alternative A: <name>", whose suffix the learner chooses."""
    for name, lines in sections(text).items():
        if name.lower().startswith(prefix.lower()):
            return name, lines
    return None, None


def word_count(lines: list[str]) -> int:
    return len(strip_fences("\n".join(lines)).split())


_SEPARATOR = re.compile(r"^:?-{3,}:?$")


def _table_cells(line: str) -> list[str] | None:
    line = line.strip()
    if "|" not in line:
        return None
    inner = line[1:] if line.startswith("|") else line
    if inner.endswith("|"):
        inner = inner[:-1]
    return [c.strip() for c in inner.split("|")]


def tables_in(text: str) -> list[dict]:
    """Every distinct Markdown table in text (fences already stripped by the caller), as
    {"header": [...], "rows": [[...], ...]}. Tables are found as contiguous runs of table-row
    lines, so two different tables in one document are never merged into one."""
    blocks, block = [], []
    for line in text.splitlines():
        cells = _table_cells(line)
        if cells is not None:
            block.append(cells)
        elif block:
            blocks.append(block)
            block = []
    if block:
        blocks.append(block)
    out = []
    for block in blocks:
        rows = [r for r in block if not (r and all(_SEPARATOR.match(c) for c in r))]
        if rows:
            out.append({"header": rows[0], "rows": rows[1:]})
    return out


def find_table(text: str, header_pattern: str) -> dict | None:
    """The first table (see tables_in) anywhere in text whose header has a cell matching
    `header_pattern` (case-insensitive substring), or None."""
    for table in tables_in(strip_fences(text)):
        if any(re.search(header_pattern, cell, re.IGNORECASE) for cell in table["header"]):
            return table
    return None


def column_index(table: dict, header_pattern: str) -> int:
    return next(i for i, cell in enumerate(table["header"])
               if re.search(header_pattern, cell, re.IGNORECASE))


_NUMBER = re.compile(r"[\d][\d,]*\.?\d*")


def first_number(text: str) -> float | None:
    m = _NUMBER.search(text.replace(",", ""))
    return float(m.group()) if m else None


def numbers_in(text: str) -> list[float]:
    """Every distinct number written in text, commas stripped first so "12,000" counts as one."""
    return [float(m) for m in _NUMBER.findall(text.replace(",", ""))]


# ---------------------------------------------------------------------------------------------
# Task 1: categories


def category_lines(text: str) -> dict[str, list[str]]:
    """{category: [matching lines]} for "- [category] ..." lines, category matched
    case-insensitively against CATEGORIES."""
    found: dict[str, list[str]] = {c: [] for c in CATEGORIES}
    for line in text.splitlines():
        m = re.match(r"^\s*[-*]\s*\[([^\]]+)\]\s*(.+)$", line)
        if not m:
            continue
        tag = m.group(1).strip().lower()
        if tag in found:
            found[tag].append(line)
    return found


# ---------------------------------------------------------------------------------------------
# Task 3: the latency SLO


_SLO = re.compile(r"\*\*Latency SLO \(p95\):\*\*\s*([\d.]+)\s*(ms|seconds?|s)\b", re.IGNORECASE)


def slo_ms(text: str) -> float | None:
    m = _SLO.search(text)
    if not m:
        return None
    value, unit = float(m.group(1)), m.group(2).lower()
    return value if unit == "ms" else value * 1000


# ---------------------------------------------------------------------------------------------
# Task 4 and 7: a dollar figure after a label


def money_after(text: str, label: str) -> float | None:
    """The dollar figure right after `label`: a plain $X.XX, or one written ~$X.XX or
    "about $X.XX"."""
    m = re.search(re.escape(label) + r"\s*(?:~|about\s+)?\$?\s*([\d,]+\.?\d*)", text,
                 re.IGNORECASE)
    return float(m.group(1).replace(",", "")) if m else None


COST_LABEL = "**Cost per 1,000 requests:**"
FALLBACK_COST_LABEL = "**Fallback cost per 1,000 requests:**"


# ---------------------------------------------------------------------------------------------
# Task 3 and 6: Evals' metric words, and a shared latency-budget table


_METRIC_TOKEN = re.compile(r"[A-Za-z]+[@^]\d+|[A-Za-z]+\^k\b", re.IGNORECASE)


def strip_metric_tokens(text: str) -> str:
    """text with recall@5, pass@3, pass^k style tokens removed, so first_number() doesn't
    mistake a metric's own subscript for the dataset size it's meant to find."""
    return _METRIC_TOKEN.sub("", text)


def latency_budget_table(text: str, slo: float | None, file: str, see: str):
    """design.md/design2.md's Architecture latency table: a p95 column, in ms or seconds
    (converted), that fits its own stated SLO. Rows whose first cell reads like a "Total" or
    "Sum" row are left out of the sum (they're a label repeating the total, not another step);
    most of the remaining rows need a real number, so an all-text column can't pass by summing
    to zero. Returns the table's total, in ms."""
    table = find_table(text, r"p95")
    if table is None:
        fail(f"{file} has no latency-budget table (a Markdown table with a p95 column). Add one "
             "in Architecture: one row per step on the request's path.", see=see)
    idx = column_index(table, r"p95")
    header = table["header"][idx]
    seconds = (re.search(r"\bsec(?:ond)?s?\b", header, re.IGNORECASE) is not None
              and re.search(r"\bms\b", header, re.IGNORECASE) is None)
    rows = [row for row in table["rows"] if not (row and TOTAL_ROW.match(row[0]))]
    values = []
    for row in rows:
        if idx < len(row):
            n = first_number(row[idx])
            if n is not None:
                values.append(n * 1000 if seconds else n)
    if rows and len(values) <= len(rows) / 2:
        fail(f"{file}'s latency-budget table has a p95 column, but most rows have no number in "
             "it. Fill in a p95 estimate for every real step (a Total or Sum row is left out "
             "here, not required to have one).", see=see)
    total = sum(values)
    if slo is not None:
        expect(total <= slo,
               f"{file}'s latency-budget table's p95 column sums to {total:g} ms, over its own "
               f"stated SLO of {slo:g} ms. Either tighten a step's budget, or raise the SLO and "
               "say why.", see=see)
    return total


# ---------------------------------------------------------------------------------------------
# Task 5: the transcript, and comparing it with its own live_run.json record


def committed_text(rel: str) -> str | None:
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=work_root(), capture_output=True,
                       text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


def transcript_lines(name: str = "review.jsonl", see: str | None = None) -> list[dict]:
    """The learner's committed work/interview-design/<name>, as a transcript interviewer.py
    wrote."""
    rel = f"work/{SLUG}/{name}"
    text = committed_text(rel)
    if text is None:
        on_disk = (work_dir() / name).is_file()
        fail(f"{rel} isn't committed yet." + (
            " It's on your disk: git add it, commit and push."
            if on_disk else
            " Run `uv run course live interview-design`, answer the follow-ups, then commit "
            f"the {name} it writes."), see=see)
    try:
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    except ValueError:
        fail(f"The committed {rel} isn't valid JSON Lines (was it edited by hand?). Run the live "
             "command again and commit the new file.", see=see)


def reply_matches_preview(text: str, preview: str) -> bool:
    """Whether `text` (a transcript line's own reply, exactly as it came back) is what live_run
    .json's `preview` -- its masked prefix -- would come from. *** stands for whatever course
    .live's masking replaced there, so it matches any text, not exactly three characters."""
    if not preview:
        return True
    pattern = r"(?:.*?)".join(re.escape(part) for part in preview.split("***"))
    return re.match(pattern, text, re.DOTALL) is not None
