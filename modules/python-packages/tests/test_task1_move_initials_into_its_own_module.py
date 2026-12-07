"""Move initials() into its own module"""

from _checks import (
    FUNCTIONS, LINES, NAMES, NO_PARENT, PKG, TASK1, TWO_WAYS, defined, defined_anywhere,
    explain_crash, imports, listing, lookalike, no_import_time_output, parse, probe, ref_initials,
    ref_report_line, rel,
)

from course.testing import expect, fail, slug, work_dir


def names_file():
    """names.py, next to report_tools.py (Task 1) or already moved into reportcard (Task 2)."""
    flat = work_dir() / "names.py"
    packaged = work_dir() / PKG / "names.py"
    if flat.is_file():
        return flat
    if packaged.is_file():
        return packaged
    moved = sorted(work_dir().glob("*/names.py"))  # into a misspelled package folder: Task 2's
    if moved:                                      # checks explain that one
        return moved[0]
    for folder in (work_dir(), work_dir() / PKG):
        near = lookalike("names.py", listing(folder),
                         taken=["report_tools.py", "grades.py", "report.py", "__init__.py",
                                "__main__.py"])
        if near:
            fail(f"I can't find {rel(folder / 'names.py')}, but there's {rel(folder / near)}. "
                 "Rename it to exactly names.py: the file's name is the module's name, and "
                 "report_tools.py imports it as names.", see=TASK1)
    fail(f"I can't find work/{slug()}/names.py. Task 1 starts by making it, next to "
         "report_tools.py, and moving def initials into it.", see=TASK1)


def test_names_has_initials():
    """names.py has initials(), and it still works"""
    path = names_file()
    tree = parse(path)
    if "initials" not in defined(tree):
        if "initials" in defined_anywhere(tree):
            fail(f"{rel(path)} has def initials, but it's indented, so Python treats it as part "
                 "of the code above it. Move def initials( to the very left edge of the line.",
                 see=FUNCTIONS)
        fail(f"I can't find def initials in {rel(path)}. Cut the whole function out of "
             "report_tools.py, docstring and all, and paste it into names.py.", see=TASK1)
    if path.parent == work_dir():
        load = "import names as m"
    else:  # already in the package: load the file on its own, so Task 2's progress can't matter
        load = ("import importlib.util as u\n"
                f"spec = u.spec_from_file_location('names', {str(path)!r})\n"
                "m = u.module_from_spec(spec)\nspec.loader.exec_module(m)")
    steps = probe([("load", load), ("call", f"value = [m.initials(n) for n in {NAMES!r}]")])
    doing = f"Importing {rel(path)}"
    if path.parent != work_dir() and not steps["load"].ok and \
            "no known parent package" in steps["load"].message:
        return  # it imports from its package: Task 2's checks load it as part of the package
    if not steps["load"].ok:
        explain_crash(steps["load"], doing)
    no_import_time_output(steps["load"], doing, "names.py")
    call = steps["call"]
    if not call.ok:
        explain_crash(call, "initials()")
    want = [ref_initials(n) for n in NAMES]
    expect(call.value == want,
           f"initials() from names.py gave {call.value!r} for {NAMES!r}, but should give "
           f"{want!r}. Move the function as it was, without changing it.", see=TASK1)


def test_report_tools_imports_initials():
    """report_tools.py imports initials() from names.py instead of having its own"""
    path = names_file()
    tools = work_dir() / "report_tools.py"
    if path.parent != work_dir() or not tools.is_file():
        return  # Task 2 has moved on: the package replaces report_tools.py
    tree = parse(tools)
    if "initials" in defined(tree):
        fail(f"{rel(tools)} still has its own def initials, so there are two copies. Cut it out "
             "of report_tools.py (don't copy it), and import it instead: "
             "from names import initials.", see=TASK1)
    found = [imp for imp in imports(tools, tree) if imp.module.split(".")[-1] == "names"
             or "names" in imp.names]
    relative = [imp for imp in found if imp.level]
    if relative:
        fail(f"{rel(tools)}, line {relative[0].line}: {relative[0].text}\nThe dot makes it a "
             "relative import, which only works inside a package, and report_tools.py isn't in "
             "one: Python stops with \"attempted relative import with no known parent "
             "package\". Write it without the dot: from names import initials.", see=NO_PARENT)
    expect(found,
           f"{rel(tools)} doesn't import initials, but report_line() uses it. Add "
           "from names import initials at the top of the file, below the docstring.",
           see=TWO_WAYS)
    steps = probe([("load", "import report_tools"),
                   ("call", f"value = [report_tools.report_line(n, s) for n, s in {LINES!r}]")])
    if not steps["load"].ok:
        explain_crash(steps["load"], "import report_tools")
    no_import_time_output(steps["load"], "import report_tools", "report_tools.py or names.py")
    call = steps["call"]
    if not call.ok:
        explain_crash(call, "report_line()")
    want = [ref_report_line(n, s) for n, s in LINES]
    expect(call.value == want,
           f"report_line() gave {call.value!r}, but should give {want!r}.", see=TASK1)
