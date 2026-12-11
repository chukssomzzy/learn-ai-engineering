"""A journal analyser: read a Markdown journal, summarise it, save it as JSON and CSV.

Each task in the lesson's "Your project" section adds to this file.
Replace each `raise NotImplementedError` with your own code.
Try your functions with:  python -i work/python-files/solution.py
Check your work with:     uv run course check python-files
"""

import csv
import json
from pathlib import Path

# The sample journal next to this file, to try your functions on, for example:
#   >>> entries(SAMPLE)
# The path is relative to the folder you run Python from, so start Python in the
# course folder. Your functions must use the path they're given, never SAMPLE.
SAMPLE = Path("work/python-files/journal.md")


# Task 1
def read_journal(path):
    """Return the whole text of the file at `path` (a Path), read as UTF-8.

    read_journal(SAMPLE) -> "# My Git journal\\n\\nWrite your entries below ..."
    """
    raise NotImplementedError


# Task 2
def entries(path):
    """Return the journal's entries as a list of (title, body) pairs, in order.

    An entry starts at a line that starts with "## ". Its title is the rest of
    that line. Its body is every line after it, up to the next "## " line,
    joined with newlines and stripped. Text before the first "## " line isn't
    part of any entry. Use read_journal().

    For a file holding "# Notes\\n\\n## Day 1\\nHello.\\n\\n## Day 2\\nBye.\\n":
      -> [("Day 1", "Hello."), ("Day 2", "Bye.")]
    """
    raise NotImplementedError


# Task 3
def summary(path):
    """Return a dictionary that sums up the journal, using entries():

    "entries": how many entries there are,
    "words":   how many words all the bodies have together (count with body.split()),
    "longest": the title of the entry whose body has the most words (the first
               one if two tie), or None if there are no entries.

    summary(SAMPLE) -> {"entries": 4, "words": 77, "longest": "Day 3"}
    """
    raise NotImplementedError


# Task 3
def write_summary(path, out_path):
    """Write summary(path) to the file `out_path` as JSON, indented by 2 spaces.

    Nothing to return: the file is the result.
    """
    raise NotImplementedError


# Task 4
def write_csv(path, out_path):
    """Write the entries to the file `out_path` as CSV, using the csv module:
    a header row ["title", "words"], then one row per entry with its title
    and the number of words in its body.

    Nothing to return: the file is the result.
    """
    raise NotImplementedError


# Task 5 (optional)
def summarise_folder(folder):
    """Return a dictionary with one key per .md file directly inside `folder`
    (a Path): the file's name, like "week1.md", mapped to summary() of that file.
    Other files, and files in folders inside it, are left out.
    """
    raise NotImplementedError


# Task 6 (optional)
def iter_entries(path):
    """A generator: yield the journal's (title, body) pairs one at a time, the
    same pairs in the same order as entries(path). Use yield, not return.

    list(iter_entries(SAMPLE)) == entries(SAMPLE)
    """
    raise NotImplementedError
