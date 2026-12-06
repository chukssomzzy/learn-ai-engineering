"""Shared helpers for this module's task checks (not a test file itself)."""

import copy
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from course.testing import call, expect, fail, get_function, load_solution, module_dir, work_dir

PATHS = "lesson.md#paths-with-pathlib"
WITH = "lesson.md#opening-a-file-with-with"
ENCODING = "lesson.md#encodings"
WHERE = "lesson.md#relative-and-absolute-paths"
JSON = "lesson.md#json"
CSV = "lesson.md#csv"
MISSING = "lesson.md#when-a-file-isnt-there"
WATCH = Path(__file__).with_name("_watch.py")

PATH_METHODS = ("read_text", "write_text", "open", "glob", "name", "suffix", "stem", "parent",
                "exists", "iterdir", "is_file")

# Crashes a beginner is likely to cause in this module: (text in the error, what to say, lesson link)
CRASHES = [
    *[(f"'str' object has no attribute '{attr}'",
       f"That value is a string, not a Path, so it has no .{attr}. Path methods only work on a "
       "Path: make one with Path(text), or pass on the Path you were given. Careful: path.name "
       "and path.stem give back strings (just the name), not Paths.",
       PATHS) for attr in PATH_METHODS],
    ("for +: 'PosixPath' and 'str'", "Join a Path and a name with /, not +: folder / \"notes.md\".",
     PATHS),
    ("for +: 'WindowsPath' and 'str'", "Join a Path and a name with /, not +: folder / \"notes.md\".",
     PATHS),
    ("for +: 'str' and 'PosixPath'", "Join a Path and a name with /, not +: folder / \"notes.md\".",
     PATHS),
    ("for /: 'str' and 'str'",
     "/ only joins paths when the left-hand side is a Path: Path(\"work\") / \"notes.md\". Two "
     "strings can't be divided.", PATHS),
    ("codec can't decode",
     "The file is saved as UTF-8, and the encoding you read it with can't understand all of its "
     "letters. Read it with encoding=\"utf-8\".", ENCODING),
    ("codec can't encode",
     "Some letters in the text can't be written in the encoding you chose. Write with "
     "encoding=\"utf-8\".", ENCODING),
    ("is not JSON serializable",
     "json.dump() takes the data first and the file second: json.dump(data, f, indent=2).", JSON),
    ("missing 1 required positional argument: 'fp'",
     "json.dump() needs the file too: json.dump(data, f, indent=2). (json.dumps(data), with an s, "
     "gives back a string instead of writing to a file.)", JSON),
    ("dumps() takes 1 positional argument",
     "json.dumps(), with an s, only makes a string: it doesn't take a file. To write to a file, use "
     "json.dump(data, f, indent=2), without the s.", JSON),
    ("argument must be str, not dict",
     "write() only takes a string. Turn the dictionary into JSON as you write it: "
     "json.dump(data, f, indent=2).", JSON),
    ("data must be str, not dict",
     "write_text() only takes a string. Turn the dictionary into JSON text first: "
     "out_path.write_text(json.dumps(data, indent=2), encoding=\"utf-8\").", JSON),
    ("not writable",
     "The file was opened for reading, which is what open() does unless you say otherwise. To "
     "write, open it with \"w\": open(out_path, \"w\", ...).", WITH),
    ("takes exactly one argument",
     "writer.writerow() takes ONE list, the whole row: writer.writerow([\"title\", \"words\"]).", CSV),
    ("Is a directory",
     "That path is a folder, not a file, so it can't be opened. folder.glob(\"*.md\") gives you "
     "the files inside it.", PATHS),
    ("iterable argument is empty",
     "With no entries there's nothing for max() to compare. Keep longest = None before the loop "
     "and only change it inside the loop, so a journal with no entries gives None.",
     "lesson.md#task-3-summarise-the-journal-as-json"),
    ("arg is an empty sequence",
     "With no entries there's nothing for max() to compare. Keep longest = None before the loop "
     "and only change it inside the loop, so a journal with no entries gives None.",
     "lesson.md#task-3-summarise-the-journal-as-json"),
]


def fn(name):
    """Load solution.py fresh and fetch one function from it."""
    return get_function(load_solution("solution.py"), name)


def show(value):
    """A value as a beginner would recognise it. Test files live in a temporary folder,
    so a Path is shown by its name only."""
    if isinstance(value, Path):
        return f"Path('.../{value.name}')"
    return repr(value)


def shown(args):
    return ", ".join(show(a) for a in args)


def wrong_file(name, args, exc):
    """Explain a FileNotFoundError: which file was opened, and why that's the wrong one."""
    missing = str(exc.filename) if exc.filename is not None else ""
    what = f"{name}({shown(args)})"
    if missing == "path" or missing == "out_path" or missing == "folder":
        fail(f"{what} tried to open a file called {missing!r}. In quotes, \"{missing}\" is just "
             f"the word {missing}: use the variable, without quotes: {missing}.", see=PATHS)
    given = [str(a) for a in args]
    if len(given) > 1 and missing == given[1]:
        fail(f"{what} tried to READ {Path(missing).name}, the file it should write, which doesn't "
             "exist yet. open() reads unless you say otherwise: open it for writing with \"w\": "
             "open(out_path, \"w\", ...).", see=WITH)
    if missing not in given:
        fail(f"{what} tried to open {missing!r}, which isn't the file it was given. Use the path in "
             f"the brackets of the def line (the one the checks pass in), not SAMPLE or a path you "
             "typed in: SAMPLE is only for trying your functions at the >>> prompt.", see=WHERE)
    fail(f"{what} crashed with FileNotFoundError: {exc}", see=MISSING)


def run(func, *args, crashes=()):
    """Call func(*args) like call(), explaining this module's usual crashes."""
    name = getattr(func, "__name__", "function")
    try:
        return func(*copy.deepcopy(args))
    except NotImplementedError:
        pass  # call() below explains it, naming the right function
    except FileNotFoundError as exc:
        wrong_file(name, args, exc)
    except Exception as exc:  # noqa: BLE001 - the learner's crash, explained below
        text = f"{type(exc).__name__}: {exc}"
        for arg in args:  # the checks' temporary folder is long and means nothing to a learner
            if isinstance(arg, Path):
                for folder in {str(arg.parent), str(arg.parent.resolve())}:
                    text = text.replace(folder, "...")
        for pattern, message, see in [*crashes, *CRASHES]:
            if pattern in text:
                fail(f"{name}({shown(args)}) crashed with {text}\n{message}", see=see)
        fail(f"{name}({shown(args)}) crashed with {text}\nTry the same call yourself with "
             "`python -i work/python-files/solution.py` to see the full error.",
             see="lesson.md#reading-an-error")
    return call(func, *copy.deepcopy(args))


def explain_none(func, args, got):
    if got is None:
        fail(f"{func.__name__}({shown(args)}) gave back None, which means no `return` line ran. "
             "Check that your function ends with a return (not a print()), after the loop, not "
             "inside it.", see="lesson.md#functions")


def journal(folder, name, text):
    """Write a test journal and give back its Path."""
    path = Path(folder) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def sample_texts():
    """The sample journal(s) a learner might read by mistake instead of the given path."""
    texts = []
    for path in (work_dir() / "journal.md", module_dir() / "starter" / "journal.md"):
        if path.is_file():
            texts.append(path.read_text(encoding="utf-8"))
    return texts


def watch(name, *paths, windows=False):
    """Run the learner's function `name` in a fresh Python, watching how it opens files.

    Gives back {"no_encoding": [...], "unclosed": [...]}: lines of solution.py that opened a
    text file without encoding=..., and lines that opened a file and never closed it.
    """
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.json"
        spec = {"solution": str(work_dir() / "solution.py"), "function": name,
                "args": [str(p) for p in paths], "windows": windows, "report": str(report)}
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONWARNINGS")}
        try:
            subprocess.run(
                [sys.executable, "-X", "warn_default_encoding", "-X", "utf8=0", str(WATCH),
                 json.dumps(spec)],
                cwd=tmp, env=env, capture_output=True, text=True, timeout=30,
            )
        except subprocess.TimeoutExpired:
            fail(f"{name}() took longer than 30 seconds. Is there a loop that never ends?",
                 see="lesson.md#reading-line-by-line")
        if not report.is_file():
            return {"no_encoding": [], "unclosed": []}
        return json.loads(report.read_text(encoding="utf-8"))


def mine(lines, names):
    """Only the problems in these functions: an earlier task's problem is reported by its own task."""
    return [line for line in lines if line["function"] in names]


def says_encoding(found, names, example):
    """Fail if any of these functions opened a text file without saying its encoding."""
    for line in mine(found["no_encoding"], names):
        fail(f"{line['function']}() opens a file without saying which encoding it's in, on line "
             f"{line['line']} of solution.py:\n    {line['code']}\nWithout encoding=..., Python "
             "guesses from your computer's settings, and on some computers (most Windows ones) it "
             "guesses wrong, so letters like é come out garbled. Say it every time: "
             f"{example}", see=ENCODING)


def closes_files(found, names):
    """Fail if any of these functions opened a file and left it open."""
    for line in mine(found["unclosed"], names):
        fail(f"{line['function']}() opens a file and never closes it, on line {line['line']} of "
             f"solution.py:\n    {line['code']}\nAn open file holds on to the computer's resources, "
             "and text you write may not reach the disk until it's closed. Open it with "
             "`with open(...) as f:` so Python closes it for you at the end of the block.", see=WITH)


def needs(module, name, task, see, check):
    """A later function relies on `name` from an earlier task: make sure that works first.

    `check(func)` gives back True when the earlier function works.
    """
    func = get_function(module, name)
    try:
        ok = check(func)
    except NotImplementedError:
        fail(f"This uses {name}() from Task {task}, which isn't written yet. Finish Task {task} "
             "first.", see=see)
    except Exception:  # noqa: BLE001 - that task's own check explains the crash
        ok = False
    expect(ok, f"This uses {name}() from Task {task}, which isn't working yet. Get the {name}() "
               "checks passing first.", see=see)
