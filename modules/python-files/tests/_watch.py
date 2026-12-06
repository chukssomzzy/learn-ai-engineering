"""Run one learner function in a fresh Python and watch how it opens files.

Not a test file: _checks.watch() starts it as

    python -X warn_default_encoding -X utf8=0 _watch.py '<json spec>'

so Python reports every text file opened without encoding=... It also notes
every file the learner's code opened and didn't close, and can make files act
the way they do on Windows (where "\\n" is written as "\\r\\n"), which is the
only place a CSV opened without newline="" shows its blank lines.

The spec is {"solution": path, "function": name, "args": [paths], "windows": bool,
"report": path}. The report is JSON: {"no_encoding": [...], "unclosed": [...]},
each item {"function", "line", "code"} for a line in the learner's file. If the
file wouldn't load or the function crashed (even with exit()), the report also
has "error": what went wrong, so the checks can say they couldn't watch it
instead of passing. No report at all means this run died before the end.
"""

import builtins
import importlib.util
import io
import json
import os
import sys
import traceback
import warnings
from pathlib import Path


def main() -> None:
    spec = json.loads(sys.argv[1])
    learner = os.path.realpath(spec["solution"])
    found = {"no_encoding": [], "unclosed": []}
    opened = []

    def where():
        """The innermost line of the learner's file on the current call stack."""
        for frame in reversed(traceback.extract_stack()):
            if os.path.realpath(frame.filename) == learner:
                return {"function": frame.name, "line": frame.lineno, "code": (frame.line or "").strip()}
        return None

    real_open = io.open
    # Finding the learner's line reads source files (traceback -> linecache), and on
    # Python 3.13 those reads go through the patched open again. Inside our own
    # bookkeeping, opens pass straight through, or it recurses forever.
    busy = [False]

    def watched_open(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None,
                     closefd=True, opener=None):
        writing = "b" not in mode and any(ch in mode for ch in "wax+")
        if spec.get("windows") and writing and newline is None:
            newline = "\r\n"  # what Windows does when newline isn't given
        f = real_open(file, mode, buffering, encoding, errors, newline, closefd, opener)
        if busy[0]:
            return f
        busy[0] = True
        try:
            line = where()
        finally:
            busy[0] = False
        if line:
            opened.append((f, line))
        return f

    def show(message, category, filename, lineno, file=None, line=None):
        if issubclass(category, EncodingWarning) and not busy[0]:
            busy[0] = True
            try:
                here = where()
            finally:
                busy[0] = False
            if here and here not in found["no_encoding"]:
                found["no_encoding"].append(here)

    module_spec = importlib.util.spec_from_file_location("learner_watched", learner)
    module = importlib.util.module_from_spec(module_spec)
    sys.modules["learner_watched"] = module
    try:
        module_spec.loader.exec_module(module)
        func = getattr(module, spec["function"])
    except BaseException as exc:  # noqa: BLE001 - reported, so the checks don't pass silently
        found["error"] = f"solution.py crashed while loading: {type(exc).__name__}: {exc}"
        Path(spec["report"]).write_text(json.dumps(found), encoding="utf-8")
        return

    builtins.open = io.open = watched_open
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("always", EncodingWarning)
            warnings.showwarning = show
            try:
                func(*[Path(a) for a in spec["args"]])
            except BaseException as exc:  # noqa: BLE001 - exit() too: reported, never passed
                if isinstance(exc, SystemExit):
                    found["error"] = "it called exit(), which stops Python there and then"
                else:
                    found["error"] = f"it crashed with {type(exc).__name__}: {exc}"
    finally:
        builtins.open = io.open = real_open

    for f, line in opened:
        if not f.closed and line not in found["unclosed"]:
            found["unclosed"].append(line)
        try:
            f.close()
        except Exception:  # noqa: BLE001
            pass
    Path(spec["report"]).write_text(json.dumps(found), encoding="utf-8")


if __name__ == "__main__":
    main()
