"""Reference solution for python-files: a journal analyser built in 6 tasks.

Written the way the lesson teaches, so tests can swap in a single mistaken
function with `write(learner, name=code)`.
"""

from pathlib import Path

HEADER = '''
import csv
import json
from pathlib import Path

SAMPLE = Path("work/python-files/journal.md")
'''

FUNCTIONS = {
    "read_journal": '''
def read_journal(path):
    return path.read_text(encoding="utf-8")
''',
    "entries": '''
def entries(path):
    found = []
    title = None
    body = []
    for line in read_journal(path).splitlines():
        if line.startswith("## "):
            if title is not None:
                found.append((title, "\\n".join(body).strip()))
            title = line[3:].strip()
            body = []
        elif title is not None:
            body.append(line)
    if title is not None:
        found.append((title, "\\n".join(body).strip()))
    return found
''',
    "summary": '''
def summary(path):
    found = entries(path)
    words = 0
    longest = None
    most = 0
    for title, body in found:
        count = len(body.split())
        words = words + count
        if longest is None or count > most:
            longest = title
            most = count
    return {"entries": len(found), "words": words, "longest": longest}
''',
    "write_summary": '''
def write_summary(path, out_path):
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary(path), f, indent=2)
''',
    "write_csv": '''
def write_csv(path, out_path):
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["title", "words"])
        for title, body in entries(path):
            writer.writerow([title, len(body.split())])
''',
    "summarise_folder": '''
def summarise_folder(folder):
    result = {}
    for path in folder.glob("*.md"):
        result[path.name] = summary(path)
    return result
''',
    "iter_entries": '''
def iter_entries(path):
    title = None
    body = []
    for line in read_journal(path).splitlines():
        if line.startswith("## "):
            if title is not None:
                yield (title, "\\n".join(body).strip())
            title = line[3:].strip()
            body = []
        elif title is not None:
            body.append(line)
    if title is not None:
        yield (title, "\\n".join(body).strip())
''',
}

# What the optional tasks look like before they're written (as in the starter).
STUBS = {
    "summarise_folder": '''
def summarise_folder(folder):
    """Return {file name: summary} for every .md file in folder."""
    raise NotImplementedError
''',
    "iter_entries": '''
def iter_entries(path):
    """Yield the journal's (title, body) pairs one at a time."""
    raise NotImplementedError
''',
}

SOLUTION = HEADER + "".join(FUNCTIONS.values())


def write(learner: Path, **replace: str) -> None:
    """Write solution.py: the reference solution with some functions replaced."""
    parts = {**FUNCTIONS, **replace}
    (learner / "work/python-files/solution.py").write_text(HEADER + "".join(parts.values()))


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks; the optional ones are still the starter stubs."""
    write(learner, **STUBS)


def break_it(learner: Path) -> None:
    """A wrong solution: every function exists but one (required) reads the sample journal."""
    write(learner, read_journal="\ndef read_journal(path):\n    return SAMPLE.read_text(encoding=\"utf-8\")\n")
