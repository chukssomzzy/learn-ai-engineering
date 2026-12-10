"""Describe the project in pyproject.toml"""

import re
import tomllib

from _checks import (
    CHECK_CSV, ENTRY, MAIN, PKG, PYPROJECT, TASK5, compare_report, explain_crash, need_file,
    needs_package, probe,
)

from course.testing import expect, fail, slug, work_dir

ENTRY_POINT = re.compile(r"^[A-Za-z_]\w*(\.[A-Za-z_]\w*)*:[A-Za-z_]\w*(\.[A-Za-z_]\w*)*$")
EXAMPLE = 'report = "reportcard.__main__:main"'


def load():
    """pyproject.toml, read with tomllib, as a dictionary."""
    inside = work_dir() / PKG / "pyproject.toml"
    if inside.is_file() and not (work_dir() / "pyproject.toml").is_file():
        fail(f"pyproject.toml is inside the reportcard folder. Move it up one level, to "
             f"work/{slug()}/pyproject.toml, next to the reportcard folder: it describes the "
             "whole project, not one package in it.", see=PYPROJECT)
    path = need_file(work_dir(), "pyproject.toml",
                     "Task 5 makes it, next to the reportcard folder.", TASK5)
    text = path.read_text(encoding="utf-8")
    if text.startswith("\ufeff"):
        fail(f"work/{slug()}/pyproject.toml starts with a hidden byte-order mark (BOM), which "
             "tomllib can't read. Save the file again as plain UTF-8, without a BOM.",
             see=PYPROJECT)
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        fail(f"tomllib can't read work/{slug()}/pyproject.toml: {exc}\nThe line and column say "
             "where. The usual cause: text without double quotes around it, like "
             "version = 0.1.0 or name = reportcard. Write version = \"0.1.0\".", see=PYPROJECT)


def project_table(data):
    project = data.get("project")
    if isinstance(project, dict):
        return project
    for key in data:
        if key != "project" and key.lower().rstrip("s") == "project":
            fail(f"pyproject.toml has a table called [{key}], but it must be exactly [project], "
                 "all lower case. Tools ignore any other name.", see=PYPROJECT)
    fail("pyproject.toml has no [project] table. Start the file with the line [project], then "
         "name, version and dependencies below it.", see=PYPROJECT)


def test_pyproject_is_valid_toml():
    """pyproject.toml is next to the package, and tomllib can read it"""
    load()


def test_project_table_describes_the_project():
    """[project] has the name, version and dependencies"""
    project = project_table(load())
    name = project.get("name")
    expect(name is not None, "[project] has no name. Add name = \"reportcard\".", see=PYPROJECT)
    expect(isinstance(name, str), f"In [project], name is {name!r}, not text. Write it in "
           "double quotes: name = \"reportcard\".", see=PYPROJECT)
    expect(name.strip().lower() == "reportcard",
           f"In [project], name is {name!r}. Call the project \"reportcard\", like its package.",
           see=TASK5)
    version = project.get("version")
    expect(version is not None, "[project] has no version. Add version = \"0.1.0\".",
           see=PYPROJECT)
    expect(isinstance(version, str),
           f"In [project], version is the number {version!r}, but a version is text, in double "
           "quotes: version = \"0.1.0\".", see=PYPROJECT)
    expect(re.fullmatch(r"\d+(\.\d+)*", version.strip()),
           f"In [project], version is {version!r}. A version is numbers with dots between "
           "them, like \"0.1.0\".", see=PYPROJECT)
    expect("dependencies" in project,
           "[project] has no dependencies. Add dependencies = []: the package needs no other "
           "packages, and the empty list says so.", see=PYPROJECT)
    deps = project["dependencies"]
    expect(isinstance(deps, list),
           f"In [project], dependencies is {deps!r}, but it should be a list, in square "
           "brackets: dependencies = [].", see=PYPROJECT)


def entry_point(data):
    """The `report` entry point's text, explaining where it went wrong."""
    project = project_table(data)
    scripts = project.get("scripts")
    if scripts is None:
        if isinstance(data.get("scripts"), dict):
            fail("pyproject.toml has a table called [scripts]. Commands go in [project.scripts], "
                 f"with the dot:\n\n[project.scripts]\n{EXAMPLE}", see=ENTRY)
        for wrong in ("script", "entry-points", "gui-scripts", "entry_points"):
            if wrong in project:
                fail(f"pyproject.toml has a table called [project.{wrong}]. Commands go in "
                     f"[project.scripts]:\n\n[project.scripts]\n{EXAMPLE}", see=ENTRY)
        if "report" in project:
            fail("report = ... is inside [project], so it's just another setting. Put it under "
                 f"its own table, [project.scripts], at the end of the file:\n\n"
                 f"[project.scripts]\n{EXAMPLE}", see=ENTRY)
        fail("pyproject.toml has no [project.scripts] table, so there's no report command. "
             f"Add this:\n\n[project.scripts]\n{EXAMPLE}", see=ENTRY)
    if not isinstance(scripts, dict):
        fail(f"In [project], scripts is {scripts!r}. Make it a table of its own:\n\n"
             f"[project.scripts]\n{EXAMPLE}", see=ENTRY)
    if "report" not in scripts:
        names = ", ".join(scripts) or "none"
        fail(f"[project.scripts] has no command called report (commands found: {names}). The "
             f"name on the left is what users type: {EXAMPLE}", see=ENTRY)
    target = scripts["report"]
    expect(isinstance(target, str),
           f"In [project.scripts], report is {target!r}, not text. Write it in double quotes: "
           f"{EXAMPLE}", see=ENTRY)
    target = target.strip()
    said = f"In [project.scripts], report = {target!r}."
    if "/" in target or "\\" in target or ".py" in target:
        fail(f"{said} That's a file's path, but an entry point names the module, with dots, "
             f"not slashes or .py: {EXAMPLE}", see=ENTRY)
    if "(" in target:
        fail(f"{said} Leave out the brackets: the entry point names the function, and the "
             f"report command calls it. {EXAMPLE}", see=ENTRY)
    if ":" not in target:
        fail(f"{said} The function's name comes after a colon, not a dot: "
             "\"reportcard.__main__:main\". That's how the installer knows where the module's "
             "name ends.", see=ENTRY)
    if target.startswith("__main__:"):
        fail(f"{said} __main__ on its own isn't your module: write its full name, with the "
             f"package: {EXAMPLE}", see=ENTRY)
    expect(ENTRY_POINT.match(target),
           f"{said} An entry point is the module's full name, a colon, and the function's "
           f"name, with no spaces: {EXAMPLE}", see=ENTRY)
    return target


def test_report_command_runs_main():
    """[project.scripts] has a report command that runs main()"""
    target = entry_point(load())
    needs_package("The report command")
    module, attr = target.split(":")
    step = probe([("entry", f"""
import importlib, sys
sys.argv = ["report", {CHECK_CSV!r}]
func = importlib.import_module({module!r})
for part in {attr!r}.split("."):
    func = getattr(func, part)
value = func()""")])["entry"]
    doing = f"The report command (it imports {module} and calls {attr}())"
    if not step.ok:
        if step.type == "SystemExit" and step.code in (0, None):
            pass  # main() ended the program itself, successfully: fine for a command
        elif step.type == "ModuleNotFoundError" and step.name == module:
            fail(f"report = {target!r} names the module {module}, which doesn't exist. Check "
                 f"the spelling: {EXAMPLE}", see=ENTRY)
        elif step.type == "AttributeError" and "has no attribute" in step.message:
            fail(f"report = {target!r}: {step.message}. After the colon, write the name of "
                 f"the function: {EXAMPLE}", see=ENTRY)
        elif step.type == "TypeError" and "positional argument" in step.message:
            if (module, attr) != ("reportcard.__main__", "main"):
                fail(f"{doing} stopped with {step.error}\nThe command calls {attr}() with nothing "
                     f"in the brackets, but {attr} needs something. The report command should "
                     f"run the whole report, so it names the function that does that: {EXAMPLE}",
                     see=ENTRY)
            fail(f"{doing} stopped with {step.error}\nThe command calls main() with nothing in "
                 "the brackets, so argv needs a default: def main(argv=None):, then, as the "
                 "first lines of main:\n\n    if argv is None:\n        argv = sys.argv[1:]",
                 see=ENTRY)
        elif "usage" in step.printed.lower():
            pass  # explained below
        else:
            explain_crash(step, doing)
    lines = [ln.rstrip() for ln in step.printed.splitlines() if ln.strip()]
    if "usage" in step.printed.lower():
        fail(f"{doing} printed {step.printed.strip()[:120]!r}, though I ran it as "
             f"`report {CHECK_CSV}`. When main() is called with nothing, it must read the "
             "arguments from sys.argv: make these the first lines of main:\n\n"
             "    if argv is None:\n        argv = sys.argv[1:]", see=ENTRY)
    compare_report(lines, doing, see=ENTRY)
    expect(step.value in (0, None) or step.type == "SystemExit",
           f"{doing} printed the report, but returned {step.value!r}. Return 0 when it worked.",
           see=MAIN)


BUILD_SYSTEM = '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"'


def build_system_table(data):
    table = data.get("build-system")
    if isinstance(table, dict):
        return table
    for key in data:
        if key != "build-system" and key.lower().replace("_", "").replace("-", "") == "buildsystem":
            fail(f"pyproject.toml has a table called [{key}], but it must be exactly "
                 f"[build-system], with a dash and all lower case. Tools ignore any other "
                 f"name:\n\n{BUILD_SYSTEM}", see=ENTRY)
    fail("pyproject.toml has no [build-system] table. Without it, uv can't install your "
         f"project, so the report command won't exist. Add this at the end:\n\n{BUILD_SYSTEM}",
         see=ENTRY)


def test_build_system_names_the_build_backend():
    """[build-system] says which tool builds the package (hatchling)"""
    table = build_system_table(load())
    requires = table.get("requires")
    expect(requires is not None,
           f"[build-system] has no requires. Add requires = [\"hatchling\"]:\n\n{BUILD_SYSTEM}",
           see=ENTRY)
    expect(isinstance(requires, list) and requires and all(isinstance(r, str) for r in requires),
           f"In [build-system], requires is {requires!r}, but it should be a list of package "
           f"names, in square brackets: requires = [\"hatchling\"].", see=ENTRY)
    expect(any(re.match(r"\s*hatchling\b", r, re.IGNORECASE) for r in requires),
           f"In [build-system], requires is {requires!r}, which doesn't list hatchling. This "
           "project is built by hatchling (it finds the reportcard folder because the project has "
           "the same name), so the tools that build it must install hatchling first: "
           "requires = [\"hatchling\"].", see=ENTRY)
    backend = table.get("build-backend")
    expect(backend is not None,
           "[build-system] has no build-backend. Add the line build-backend = "
           f"\"hatchling.build\" under requires:\n\n{BUILD_SYSTEM}", see=ENTRY)
    expect(backend == "hatchling.build",
           f"In [build-system], build-backend is {backend!r}. For this project it is exactly "
           f"\"hatchling.build\" (with the .build): build-backend = \"hatchling.build\".",
           see=ENTRY)
