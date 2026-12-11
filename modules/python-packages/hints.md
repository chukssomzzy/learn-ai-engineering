# Hints: Modules, packages and uv

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Move initials() into its own module

<details><summary>Hint 1</summary>Make <code>work/python-packages/names.py</code>, next to <code>report_tools.py</code>. Cut the whole <code>def initials</code> (from the <code>def</code> line to the end of its <code>return</code> line) out of <code>report_tools.py</code> and paste it into <code>names.py</code>, at the left edge.</details>
<details><summary>Hint 2</summary>In <code>report_tools.py</code>, below the docstring at the top, write <code>from names import initials</code>. Then <code>python work/python-packages/report_tools.py</code> prints the same two lines as before.</details>
<details><summary>Hint 3: "still has its own def initials"?</summary>You copied the function instead of moving it. Delete <code>def initials</code> from <code>report_tools.py</code>: the import gives it the one in <code>names.py</code>.</details>
<details><summary>Hint 4: "no known parent package"?</summary>No dot here: <code>from names import initials</code>. A dot means "in this package", and <code>report_tools.py</code> isn't in one.</details>
<details><summary>Hint 5: "name 'initials' is not defined"?</summary><code>import names</code> gives you the module, so you'd have to write <code>names.initials(name)</code>. Import the function itself: <code>from names import initials</code>.</details>

## Task 2: Turn the tools into a package

<details><summary>Hint 1</summary>Make the folder <code>work/python-packages/reportcard</code>. In it: <code>names.py</code> (moved from the folder above), <code>grades.py</code> with <code>def grade</code>, <code>report.py</code> with <code>def report_line</code>, and <code>__init__.py</code>. Then delete <code>report_tools.py</code>.</details>
<details><summary>Hint 2: report.py</summary>Its first lines, after the docstring: <code>from .grades import grade</code> and <code>from .names import initials</code>. Then <code>def report_line</code>, unchanged.</details>
<details><summary>Hint 3: __init__.py</summary>A docstring, then <code>from .grades import grade</code>, <code>from .names import initials</code>, <code>from .report import report_line</code>. The file is called <code>__init__.py</code>: two underscores on each side of <code>init</code>.</details>
<details><summary>Hint 4: "No module named 'names'" or "with no dot means a top-level"?</summary>Inside the package, every import of a sibling module needs the dot: <code>from .names import initials</code>, not <code>from names import initials</code>.</details>
<details><summary>Hint 5: "circular import", or "imports ... from the package itself"?</summary>Inside the package, import each function from the file that defines it (<code>from .grades import grade</code>), never from the package itself (<code>from reportcard import grade</code> or <code>from . import grade</code>).</details>
<details><summary>Hint 6: "is still there, next to the reportcard folder"?</summary>Delete the old <code>report_tools.py</code> and <code>names.py</code> in <code>work/python-packages</code>. Everything they had now lives in <code>reportcard/</code>.</details>

## Task 3: Print the report with python -m

<details><summary>Hint 1</summary><code>reportcard/__main__.py</code> starts with a docstring, then <code>import csv</code>, <code>import sys</code> and <code>from .report import report_line</code>.</details>
<details><summary>Hint 2: main</summary><code>def main(argv):</code>, then <code>with open(argv[0], newline="", encoding="utf-8") as f:</code>, then <code>for row in csv.DictReader(f):</code>, then <code>print(report_line(row["name"], int(row["score"])))</code>. After the <code>with</code> block, <code>return 0</code>.</details>
<details><summary>Hint 3: the bottom of the file</summary>At the left edge: <code>if __name__ == "__main__":</code>, and indented under it, <code>sys.exit(main(sys.argv[1:]))</code>.</details>
<details><summary>Hint 4: "it ran main() straight away"?</summary>The call to <code>main</code> is at the left edge, so it runs whenever the file is imported. Indent it under <code>if __name__ == "__main__":</code>.</details>
<details><summary>Hint 5: "printed the report for scores.csv" or "opens scores.csv"?</summary>Open <code>argv[0]</code>, the file the user named, not <code>"scores.csv"</code>. The checks give it a file of their own.</details>
<details><summary>Hint 6: "not supported between instances of 'str' and 'int'"?</summary>Every CSV value is text. Pass <code>int(row["score"])</code> to <code>report_line</code>, not <code>row["score"]</code>.</details>
<details><summary>Hint 7: "read the header row", or "printed a line for the header row too"?</summary>Don't use <code>csv.reader</code>: it gives you the header row, <code>name,score</code>, as if it were a student. Loop over <code>csv.DictReader(f)</code> instead: it reads the header for you, and each <code>row</code> is a dictionary, so <code>row["name"]</code> and <code>row["score"]</code> work.</details>
<details><summary>Hint 8: "didn't use the list it was given"?</summary>Inside <code>main</code>, use the parameter: <code>argv[0]</code>, not <code>sys.argv[1]</code>. <code>main(argv)</code> gets its list from whoever calls it: <code>sys.exit(main(sys.argv[1:]))</code> at the bottom of the file hands it the real one.</details>
<details><summary>Hint 9: "No module named reportcard"?</summary>Run it from the project folder: <code>(cd work/python-packages && python -m reportcard scores.csv)</code>, brackets included.</details>

## Task 4: Handle a missing file name

<details><summary>Hint 1</summary>First lines of <code>main</code>: <code>if not argv:</code>, then (indented) <code>print("usage: python -m reportcard &lt;scores.csv&gt;", file=sys.stderr)</code> and <code>return 1</code>. <code>file=sys.stderr</code> sends the message to stderr, where messages belong.</details>
<details><summary>Hint 2</summary>Wrap the <code>with</code> block in <code>try:</code>: the <code>with</code> line and everything under it move in one more level (4 more spaces), and <code>except</code> lines up with <code>try</code>. Then <code>except FileNotFoundError:</code>, <code>print(f"error: can't find {argv[0]}", file=sys.stderr)</code>, <code>return 1</code>. Keep <code>return 0</code> after it all.</details>
<details><summary>Hint 3: "Your except catches too much"?</summary>Write <code>except FileNotFoundError:</code> exactly, not <code>except Exception:</code> and not a bare <code>except:</code>. Those catch every error, so a score like <code>abc</code> would be hidden behind your message (or called a missing file). Anything else should still stop with its traceback, so you can see the bug and fix it. The check refuses the broad handlers however the message is worded.</details>
<details><summary>Hint 4: "its exit code is 0"?</summary><code>main</code> must <code>return 1</code> after printing the message, and the bottom line must be <code>sys.exit(main(sys.argv[1:]))</code>: <code>sys.exit</code> hands that number to the terminal.</details>

## Task 5: Describe the project in pyproject.toml

<details><summary>Hint 1</summary>Copy the file from step 1 of Task 5 into <code>work/python-packages/pyproject.toml</code>, next to the <code>reportcard</code> folder, not inside it.</details>
<details><summary>Hint 2: "tomllib can't read"?</summary>Every piece of text needs double quotes: <code>name = "reportcard"</code>, <code>version = "0.1.0"</code>, <code>report = "reportcard.__main__:main"</code>.</details>
<details><summary>Hint 3: the entry point</summary>Dots between the parts of the module's name, a colon before the function's name, nothing else: <code>"reportcard.__main__:main"</code>.</details>
<details><summary>Hint 4: "has no [build-system] table", "build-backend"?</summary>The end of <code>pyproject.toml</code> needs its own table, so uv knows how to build the project: <code>[build-system]</code>, then <code>requires = ["hatchling"]</code>, then <code>build-backend = "hatchling.build"</code>. The name has a dash, not an underscore.</details>
<details><summary>Hint 5: "no [project.scripts] table", or "report = ... is inside [project]"?</summary><code>[project.scripts]</code> is a table of its own, with the dot, on a new line after the <code>[project]</code> settings. The line <code>report = "reportcard.__main__:main"</code> goes under it, not under <code>[project]</code>.</details>
<details><summary>Hint 6: "argv needs a default" or "printed usage"?</summary><code>def main(argv=None):</code>, and as the first lines of <code>main</code>: <code>if argv is None:</code> then <code>argv = sys.argv[1:]</code>. The bottom line becomes <code>sys.exit(main())</code>.</details>

## Task 6 (optional): Test your package

<details><summary>Hint 1</summary><code>work/python-packages/tests/test_reportcard.py</code> starts with <code>from reportcard import grade, initials, report_line</code>. Then tests like <code>def test_90_is_an_a(): assert grade(90) == "A"</code>.</details>
<details><summary>Hint 2: "No module named 'reportcard'"?</summary>Add <code>[tool.pytest.ini_options]</code> and, under it, <code>pythonpath = ["."]</code> at the end of <code>pyproject.toml</code>. Run the tests with <code>uv run pytest work/python-packages/tests</code> from the course folder.</details>
<details><summary>Hint 3: "no file whose name starts with test_"?</summary>pytest only collects files named <code>test_something.py</code> (or <code>something_test.py</code>), in the <code>tests</code> folder, and inside them only functions whose names start with <code>test_</code>.</details>
<details><summary>Hint 4: "FileNotFoundError" in a test?</summary>A test that opens a file by a relative path like <code>"scores.csv"</code> only works from one folder. Build the path from the test file's own place: <code>from pathlib import Path</code>, then <code>Path(__file__).parent.parent / "scores.csv"</code>. Or write a tiny CSV in <code>tmp_path</code>, which pytest gives to any test that asks for it.</details>
<details><summary>Hint 5: a planted bug slipped through?</summary>For <code>grade</code>, test a score that isn't an A: <code>grade(89) == "B"</code>. For <code>report_line</code>, compare a whole line: <code>report_line("Grace Hopper", 85) == "Grace Hopper (G.H.): 85, grade B"</code>.</details>

## "crashed", "stopped with ..." or every check fails

<details><summary>Hint 1</summary>Run it yourself, from the course folder: <code>(cd work/python-packages && python -m reportcard scores.csv)</code>. Read the error from the bottom up; skip the <code>&lt;frozen runpy&gt;</code> lines. The last <code>File</code> line is the line in your code that failed.</details>
<details><summary>Hint 2</summary>"couldn't read" usually means a function was pasted with spaces in front of its <code>def</code>, or a piece of a function was left behind when you moved it. Every <code>def</code> starts at the left edge.</details>
