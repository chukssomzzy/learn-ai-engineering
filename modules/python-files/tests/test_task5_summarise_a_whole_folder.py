"""Summarise a whole folder"""

from pathlib import Path

from _checks import PATHS, explain_none, journal, needs, run, show

from course.testing import expect, fail, get_function, load_solution

OPTIONAL = True
STEPS = "lesson.md#task-5-summarise-a-whole-folder"

WEEK1 = "# Week 1\n\n## Monday\nFirst commit.\n\n## Tuesday\nFirst branch, merged.\n"
WEEK2 = "# Week 2\n\n## Monday\nA merge conflict at the café, fixed.\n"
SUMMARIES = {
    "week1.md": {"entries": 2, "words": 5, "longest": "Tuesday"},
    "week2.md": {"entries": 1, "words": 7, "longest": "Monday"},
}


def ready(tmp_path):
    """summarise_folder() relies on summary(): make sure it works first."""
    module = load_solution("solution.py")
    path = journal(tmp_path / "check", "week1.md", WEEK1)
    needs(module, "summary", 3, "lesson.md#task-3-summarise-the-journal-as-json",
          lambda summary: summary(path) == SUMMARIES["week1.md"])
    return module


def folder_of(tmp_path):
    """Two journals, plus files the function must leave out."""
    folder = tmp_path / "journals"
    journal(folder, "week1.md", WEEK1)
    journal(folder, "week2.md", WEEK2)
    journal(folder, "notes.txt", "## Not a journal\nJust notes.\n")
    journal(folder, Path("old") / "week0.md", "## Ancient\nHistory.\n")
    return folder


def summarised(summarise_folder, folder):
    got = run(summarise_folder, folder)
    what = f"summarise_folder({show(folder)}) gave back"
    explain_none(summarise_folder, (folder,), got)
    expect(isinstance(got, dict), f"{what} {got!r}. It should give back a dictionary: "
                                  "{file name: summary}.", see=STEPS)
    return got


def test_summarise_folder_summarises_every_journal(tmp_path):
    """summarise_folder() summarises every .md file by name"""
    summarise_folder = get_function(ready(tmp_path), "summarise_folder")
    folder = folder_of(tmp_path)
    got = summarised(summarise_folder, folder)
    keys = list(got)
    if any(isinstance(k, Path) for k in keys) or any(isinstance(k, str) and "/" in k for k in keys):
        fail(f"The keys are {[show(k) if isinstance(k, Path) else k for k in keys]!r}: whole paths. "
             "Use just the file's name as the key: result[path.name] = summary(path).", see=PATHS)
    if sorted(map(str, keys)) == ["week1", "week2"]:
        fail(f"The keys are {keys!r}: the names without .md. path.stem drops the ending; use "
             "path.name, which keeps it.", see=PATHS)
    for key in SUMMARIES:
        expect(key in got, f"There's no {key!r} in the result, but it's a .md file in the folder. "
                           f"The keys found were {keys!r}.", see=STEPS)
        expect(got[key] == SUMMARIES[key],
               f"The summary for {key!r} should be {SUMMARIES[key]!r}, but it was {got[key]!r}. "
               "Use summary(path) for each file.", see=STEPS)


def test_summarise_folder_leaves_out_other_files(tmp_path):
    """summarise_folder() leaves out other files and folders inside it"""
    summarise_folder = get_function(ready(tmp_path), "summarise_folder")
    got = summarised(summarise_folder, folder_of(tmp_path))
    keys = sorted(map(str, got))
    if "notes.txt" in keys:
        fail(f"The keys are {keys!r}: notes.txt isn't a journal. Only take the files whose name "
             "ends in .md: folder.glob(\"*.md\").", see=PATHS)
    if any("week0" in k for k in keys):
        fail(f"The keys are {keys!r}: week0.md is in a folder INSIDE the folder, so it's left out. "
             "folder.glob(\"*.md\") only looks directly in the folder; \"**/*.md\" and rglob() "
             "look in every folder inside it too.", see=PATHS)
    expect(keys == sorted(SUMMARIES),
           f"The keys should be {sorted(SUMMARIES)!r}, but they were {keys!r}.", see=STEPS)
    empty = tmp_path / "nothing"
    empty.mkdir()
    got = summarised(summarise_folder, empty)
    expect(got == {}, f"For an empty folder, summarise_folder() should give back {{}}, but it gave "
                      f"back {got!r}.", see=STEPS)


def test_summarise_folder_uses_summary(tmp_path):
    """summarise_folder() uses summary()"""
    module = ready(tmp_path)
    summarise_folder = get_function(module, "summarise_folder")
    folder = folder_of(tmp_path)
    if summarised(summarise_folder, folder) != SUMMARIES:
        fail("summarise_folder() isn't giving the right answer yet: see the checks above.", see=STEPS)
    module.summary = lambda path: "STAND-IN"
    expect(summarised(summarise_folder, folder) == {"week1.md": "STAND-IN", "week2.md": "STAND-IN"},
           "summarise_folder() gives the right answer, but doesn't call your summary() function. "
           "Use summary(path) for each file.", see=STEPS)
