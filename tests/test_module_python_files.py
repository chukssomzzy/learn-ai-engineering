"""python-files: the module's checks, driven through the CLI.

Each mistake variant keeps every other function correct (via python_files.write),
so the check for the mistaken task is the one that fails and explains itself.
"""

import ast
import csv
import doctest
import json
import re
import tempfile
from pathlib import Path

import pytest
from helpers import ROOT, course, start
from solutions import python_files
from solutions.python_files import FUNCTIONS

MODULE = ROOT / "modules/python-files"

READ = FUNCTIONS["read_journal"]
ENTRIES = FUNCTIONS["entries"]
SUMMARY = FUNCTIONS["summary"]
WRITE = FUNCTIONS["write_summary"]
CSV = FUNCTIONS["write_csv"]
FOLDER = FUNCTIONS["summarise_folder"]
ITER = FUNCTIONS["iter_entries"]


def check(learner):
    return course(learner, "check", "python-files")


def fn(name, body):
    return f"\ndef {name}:\n" + "".join(f"    {line}\n" for line in body.strip("\n").split("\n"))


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"


def test_starter_functions_match_the_reference():
    starter = ast.parse((MODULE / "starter/solution.py").read_text())
    names = [n.name for n in starter.body if isinstance(n, ast.FunctionDef)]
    assert names == list(FUNCTIONS)


def test_the_sample_journal_gives_the_lesson_answers():
    """The lesson and the starter promise these results for starter/journal.md."""
    namespace = {}
    exec(python_files.SOLUTION, namespace)  # noqa: S102 - our own reference code
    sample = MODULE / "starter/journal.md"
    lesson = (MODULE / "lesson.md").read_text()
    starter = (MODULE / "starter/solution.py").read_text()
    result = namespace["summary"](sample)
    assert result == {"entries": 4, "words": 77, "longest": "Day 3"}
    assert repr(result) in lesson and json.dumps(result, indent=2) in lesson
    assert '{"entries": 4, "words": 77, "longest": "Day 3"}' in starter
    assert repr(namespace["entries"](sample)[1]) in lesson
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "entries.csv"
        namespace["write_csv"](sample, out)
        with open(out, newline="", encoding="utf-8") as f:
            table = "\n".join(",".join(row) for row in csv.reader(f))
    assert table in lesson


def test_unwritten_functions_are_explained(learner):
    start(learner, "python-files")
    r = check(learner)
    assert r.returncode == 1 and "isn't written yet" in r.stdout
    assert "Task 1: Read the journal" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, "python-files")
    python_files.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 5 (optional): Summarise a whole folder" in r.stdout
    assert "Task 6 (optional): Stream the entries one at a time" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, "python-files")
    python_files.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "4/4 tasks done" in r.stdout
    assert "✗ Task 5 (optional)" in r.stdout and "summarise_folder() isn't written yet" in r.stdout
    assert "· Task 6 (optional): Stream the entries one at a time" in r.stdout


def test_stream_task_alone_is_explained_when_unwritten(learner):
    start(learner, "python-files")
    python_files.write(learner, iter_entries=python_files.STUBS["iter_entries"])
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "iter_entries() isn't written yet" in r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, "python-files")
    python_files.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "isn't the file it was given" in r.stdout


MISTAKES = {
    # Task 1
    "read_sample": (
        dict(read_journal=READ.replace("path.read_text", "SAMPLE.read_text")),
        "isn't the file it was given",
    ),
    "read_sample_absolute": (
        dict(read_journal=fn("read_journal(path)",
                             'return (Path(__file__).parent / "journal.md").read_text(encoding="utf-8")')),
        "the same text for two different files",
    ),
    "read_quoted_path": (
        dict(read_journal=fn("read_journal(path)", 'return Path("path").read_text(encoding="utf-8")')),
        "a file called 'path'",
    ),
    "read_no_encoding": (
        dict(read_journal=READ.replace('encoding="utf-8"', "")),
        "without saying which encoding",
    ),
    "read_open_no_encoding": (
        dict(read_journal=fn("read_journal(path)", "with open(path) as f:\n    return f.read()")),
        "with open(path) as f:",
    ),
    "read_latin1": (
        dict(read_journal=READ.replace("utf-8", "latin-1")),
        "garbled, because the file was read as latin-1",
    ),
    "read_ascii": (
        dict(read_journal=READ.replace("utf-8", "ascii")),
        "can't understand all of its letters",
    ),
    "read_not_closed": (
        dict(read_journal=fn("read_journal(path)", 'f = open(path, encoding="utf-8")\nreturn f.read()')),
        "never closes it",
    ),
    "read_lines": (
        dict(read_journal=fn("read_journal(path)", 'with open(path, encoding="utf-8") as f:\n    return f.readlines()')),
        "a list of lines",
    ),
    "read_first_line": (
        dict(read_journal=fn("read_journal(path)", 'with open(path, encoding="utf-8") as f:\n    return f.readline()')),
        "only the first line",
    ),
    "read_stripped": (
        dict(read_journal=READ.replace('encoding="utf-8")', 'encoding="utf-8").strip()')),
        "don't strip() it",
    ),
    "read_print": (
        dict(read_journal=READ.replace("return ", "print(").replace('"utf-8")', '"utf-8"))')),
        "gave back None",
    ),
    # Task 2
    "entries_title_keeps_hashes": (
        dict(entries=ENTRIES.replace("title = line[3:].strip()", "title = line")),
        "they still have the #s at the start",
    ),
    "entries_missing_last": (
        dict(entries=ENTRIES.replace(
            '    if title is not None:\n        found.append((title, "\\n".join(body).strip()))\n    return found',
            "    return found")),
        "the LAST entry is missing",
    ),
    "entries_empty_first": (
        dict(entries=ENTRIES.replace(
            '            if title is not None:\n                found.append((title, "\\n".join(body).strip()))\n',
            '            found.append((title, "\\n".join(body).strip()))\n')),
        "there's an empty entry before the first one",
    ),
    "entries_single_hash": (
        dict(entries=ENTRIES.replace('line.startswith("## ")', 'line.startswith("#")')),
        "the text before the first \"## \" line was counted as an entry",
    ),
    "entries_hashes_anywhere": (
        dict(entries=ENTRIES.replace('line.startswith("## ")', '"## " in line')),
        "Only lines that START with \"## \" (two #s and a space) are headings",
    ),
    "entries_body_not_stripped": (
        dict(entries=ENTRIES.replace('"\\n".join(body).strip()', '"\\n".join(body)')),
        "it still has the blank lines around it",
    ),
    "entries_body_joined_with_nothing": (
        dict(entries=ENTRIES.replace('"\\n".join(body).strip()', '"".join(body).strip()')),
        "not \"\".join(body)",
    ),
    "entries_body_list": (
        dict(entries=ENTRIES.replace('"\\n".join(body).strip()', "body")),
        "a body that's a list of lines",
    ),
    "entries_dict": (
        dict(entries=fn("entries(path)", """
found = {}
for title, body in pairs(path):
    found[title] = body
return found""") + ENTRIES.replace("def entries(", "def pairs(")),
        "Give back a LIST of (title, body) pairs",
    ),
    "entries_reads_the_file_again": (
        dict(entries=ENTRIES.replace("read_journal(path)", 'path.read_text(encoding="utf-8")')),
        "doesn't call your read_journal() function",
    ),
    "entries_reads_sample": (
        dict(entries=ENTRIES.replace("read_journal(path)", "read_journal(SAMPLE)")),
        "isn't the file it was given",
    ),
    "entries_before_read_journal_written": (
        dict(read_journal=fn("read_journal(path)", "raise NotImplementedError")),
        "read_journal() isn't written yet",
    ),
    # Task 3
    "summary_counts_characters": (
        dict(summary=SUMMARY.replace("count = len(body.split())", "count = len(body)")),
        "which is the number of CHARACTERS",
    ),
    "summary_counts_the_whole_file": (
        dict(summary=SUMMARY.replace("words = words + count", "words = len(read_journal(path).split())")),
        "counts every word in the file",
    ),
    "summary_last_tie_wins": (
        dict(summary=SUMMARY.replace("count > most", "count >= most")),
        "when entries tie the FIRST one wins",
    ),
    "summary_longest_is_a_count": (
        dict(summary=SUMMARY.replace("longest = title", "longest = count")),
        "a number. It should be the TITLE",
    ),
    "summary_max_on_empty": (
        dict(summary=fn("summary(path)", """
found = entries(path)
words = 0
counts = []
for title, body in found:
    words = words + len(body.split())
    counts.append(len(body.split()))
longest = found[counts.index(max(counts))][0]
return {"entries": len(found), "words": words, "longest": longest}""")),
        "nothing for max() to compare",
    ),
    "summary_wrong_keys": (
        dict(summary=SUMMARY.replace('"words": words', '"word_count": words')),
        "the keys should be exactly",
    ),
    "summary_repeats_entries": (
        dict(summary=SUMMARY.replace("found = entries(path)", "found = my_entries(path)")
             + ENTRIES.replace("def entries(", "def my_entries(")),
        "doesn't call your entries() function",
    ),
    "write_str_of_dict": (
        dict(write_summary=WRITE.replace("json.dump(summary(path), f, indent=2)", "f.write(str(summary(path)))")),
        "what str() or print() shows",
    ),
    "write_no_indent": (
        dict(write_summary=WRITE.replace(", indent=2", "")),
        "all on one line",
    ),
    "write_indent_4": (
        dict(write_summary=WRITE.replace("indent=2", "indent=4")),
        "indented by 4 spaces",
    ),
    "write_dumps_only": (
        dict(write_summary=fn("write_summary(path, out_path)", "return json.dumps(summary(path), indent=2)")),
        "didn't write anything to out_path",
    ),
    "write_fixed_name": (
        dict(write_summary=WRITE.replace("open(out_path,", 'open("summary.json",')),
        "didn't create the file it was given",
    ),
    "write_read_mode": (
        dict(write_summary=WRITE.replace('open(out_path, "w",', "open(out_path,")),
        "tried to READ summary.json",
    ),
    "write_dict_to_write": (
        dict(write_summary=WRITE.replace("json.dump(summary(path), f, indent=2)", "f.write(summary(path))")),
        "write() only takes a string",
    ),
    "write_dump_swapped": (
        dict(write_summary=WRITE.replace("json.dump(summary(path), f, indent=2)", "json.dump(f, summary(path), indent=2)")),
        "takes the data first and the file second",
    ),
    "write_dumps_with_file": (
        dict(write_summary=WRITE.replace("json.dump(", "json.dumps(")),
        "json.dumps(), with an s, only makes a string",
    ),
    "write_no_encoding": (
        dict(write_summary=WRITE.replace(', encoding="utf-8"', "")),
        "open(out_path, \"w\", encoding=\"utf-8\")",
    ),
    "write_not_closed": (
        dict(write_summary=fn("write_summary(path, out_path)",
                              'json.dump(summary(path), open(out_path, "w", encoding="utf-8"), indent=2)')),
        "never closes it",
    ),
    "write_function_not_called": (  # the lesson's old example named its dictionary summary
        dict(write_summary=WRITE.replace("json.dump(summary(path),", "json.dump(summary,")),
        "That's the function summary itself",
        "takes the data first and the file second",
    ),
    "write_dump_to_path": (
        dict(write_summary=fn("write_summary(path, out_path)", "json.dump(summary(path), out_path, indent=2)")),
        "json.dump() needs the open file f, not the Path",
    ),
    "write_opens_the_journal": (
        dict(write_summary=WRITE.replace('open(out_path, "w",', 'open(path, "w",')),
        "wrote over the journal it was given (path)",
    ),
    "write_works_it_out_again": (
        dict(write_summary=WRITE.replace("summary(path)", "my_summary(path)")
             + SUMMARY.replace("def summary(", "def my_summary(")),
        "doesn't call your summary() function",
    ),
    # Task 4
    "csv_no_newline": (
        dict(write_csv=CSV.replace('newline="", ', "")),
        "blank line after every row on Windows",
    ),
    "csv_windows_line_endings": (  # what a missing newline="" looks like on a real Windows machine
        dict(write_csv=CSV.replace('newline=""', 'newline="\\r\\n"')),
        "The CSV file has blank rows in it",
    ),
    "csv_joined_by_hand": (
        dict(write_csv=fn("write_csv(path, out_path)", """
lines = ["title,words"]
for title, body in entries(path):
    lines.append(title + "," + str(len(body.split())))
out_path.write_text("\\n".join(lines) + "\\n", encoding="utf-8")""")),
        "so it was split across two columns",
    ),
    "csv_no_header": (
        dict(write_csv=CSV.replace('        writer.writerow(["title", "words"])\n', "")),
        "The header row is missing",
    ),
    "csv_header_writerows": (
        dict(write_csv=CSV.replace('writer.writerow(["title", "words"])', 'writer.writerows(["title", "words"])')),
        "one letter per column",
    ),
    "csv_writerow_two_args": (
        dict(write_csv=CSV.replace('writer.writerow(["title", "words"])', 'writer.writerow("title", "words")')),
        "takes ONE list",
    ),
    "csv_body_not_count": (
        dict(write_csv=CSV.replace("[title, len(body.split())]", "[title, body]")),
        "not the body itself",
    ),
    "csv_append_mode": (
        dict(write_csv=CSV.replace('open(out_path, "w",', 'open(out_path, "a",')),
        "left the rows in the file twice",
    ),
    "csv_no_encoding": (
        dict(write_csv=CSV.replace(', encoding="utf-8"', "")),
        "without saying which encoding",
    ),
    "csv_not_closed": (
        dict(write_csv=fn("write_csv(path, out_path)", """
writer = csv.writer(open(out_path, "w", newline="", encoding="utf-8"))
writer.writerow(["title", "words"])
for title, body in entries(path):
    writer.writerow([title, len(body.split())])""")),
        "never closes it",
    ),
    "csv_writer_on_path": (
        dict(write_csv=CSV.replace("csv.writer(f)", "csv.writer(out_path)")),
        "csv.writer() needs the open file f, not the Path",
    ),
    "csv_opens_the_journal": (
        dict(write_csv=CSV.replace('open(out_path, "w",', 'open(path, "w",')),
        "wrote over the journal it was given (path)",
    ),
    "csv_fixed_name": (
        dict(write_csv=CSV.replace("open(out_path,", 'open("entries.csv",')),
        "didn't create the file it was given",
    ),
    # Task 5
    "folder_listdir_names": (
        dict(summarise_folder=fn("summarise_folder(folder)", """
import os
result = {}
for name in os.listdir(folder):
    if name.endswith(".md"):
        result[name] = summary(name)
return result""")),
        "That value is a string, not a Path",
    ),
    "folder_plus": (
        dict(summarise_folder=FOLDER.replace("summary(path)", 'summary(folder + "/" + path.name)')),
        "Join a Path and a name with /, not +",
    ),
    "folder_every_file": (
        dict(summarise_folder=FOLDER.replace('"*.md"', '"*"').replace(
            "        result[path.name]", "        if path.is_file():\n            result[path.name]")),
        "notes.txt isn't a journal",
    ),
    "folder_rglob": (
        dict(summarise_folder=FOLDER.replace("folder.glob(", "folder.rglob(")),
        "week0.md is in a folder INSIDE the folder",
    ),
    "folder_key_is_path": (
        dict(summarise_folder=FOLDER.replace("result[path.name]", "result[path]")),
        "whole paths",
    ),
    "folder_key_is_stem": (
        dict(summarise_folder=FOLDER.replace("result[path.name]", "result[path.stem]")),
        "path.stem drops the ending",
    ),
    "folder_summary_of_folder": (
        dict(summarise_folder=FOLDER.replace("summary(path)", "summary(folder)")),
        "That path is a folder, not a file",
    ),
    # Task 6
    "iter_returns_a_list": (
        dict(iter_entries=ITER.replace("    title = None\n", "    found = []\n    title = None\n", 1)
             .replace("yield (", "found.append((").replace(".strip())", ".strip()))")
             + "    return found\n"),
        "A generator hands its items out one at a time",
    ),
    "iter_no_yield_prints": (
        dict(iter_entries=ITER.replace("yield (", "print((").replace(".strip())", ".strip()))")),
        "gave back None",
    ),
    "iter_forgets_the_last_entry": (
        dict(iter_entries=ITER.rsplit("    if title is not None:", 1)[0]),
        "the LAST entry is missing",
    ),
    "iter_titles_only": (
        dict(iter_entries=ITER.replace('yield (title, "\\n".join(body).strip())', "yield title")),
        "isn't a (title, body) pair",
    ),
    "iter_unstripped_bodies": (
        dict(iter_entries=ITER.replace('"\\n".join(body).strip()', '"\\n".join(body)')),
        "the bodies aren't",
    ),
    "iter_starts_with_an_empty_entry": (
        dict(iter_entries=ITER.replace("            if title is not None:\n                yield",
                                       "            if True:\n                yield")),
        "an empty entry came first",
    ),
    "iter_reads_the_sample": (
        dict(iter_entries=ITER.replace("read_journal(path)", "read_journal(SAMPLE)")),
        "which isn't the file it was given",
    ),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, message, *wrong = MISTAKES[name]
    start(learner, "python-files")
    python_files.write(learner, **replace)
    r = check(learner)
    assert message in r.stdout, r.stdout
    if name.startswith(("folder_", "iter_")):  # the optional tasks: shown, but don't block
        task = 5 if name.startswith("folder_") else 6
        assert f"✗ Task {task} (optional)" in r.stdout, r.stdout
        assert r.returncode == 0, r.stdout
    else:
        assert r.returncode == 1, r.stdout
    for w in wrong:
        assert w not in r.stdout, r.stdout


def test_summary_gets_its_tick_before_write_summary_is_written(learner):
    start(learner, "python-files")
    python_files.write(learner, write_summary=fn("write_summary(path, out_path)", "raise NotImplementedError"))
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✓ summary() counts the entries and the words" in r.stdout
    assert "✓ summary() names the longest entry" in r.stdout
    assert "write_summary() isn't written yet" in r.stdout


@pytest.mark.parametrize("code", [
    # Other correct ways to write the functions must pass too.
    dict(read_journal=fn("read_journal(path)", 'with open(path, encoding="utf-8") as f:\n    return f.read()')),
    dict(read_journal=fn("read_journal(path)", 'with path.open(encoding="UTF-8") as f:\n    return f.read()')),
    dict(entries=fn("entries(path)", '''
found = []
for line in read_journal(path).splitlines():
    if line.startswith("## "):
        found.append([line[3:].strip(), ""])
    elif found:
        found[-1][1] = found[-1][1] + line + "\\n"
result = []
for title, body in found:
    result.append((title, body.strip()))
return result''')),
    dict(entries=fn("entries(path)", '''
text = "\\n" + read_journal(path)
found = []
for chunk in text.split("\\n## ")[1:]:
    lines = chunk.split("\\n")
    found.append((lines[0].strip(), "\\n".join(lines[1:]).strip()))
return found''')),
    dict(summary=fn("summary(path)", '''
found = entries(path)
counts = [len(body.split()) for title, body in found]
longest = None
if found:
    longest = found[counts.index(max(counts))][0]
return {"entries": len(found), "words": sum(counts), "longest": longest}''')),
    dict(write_summary=fn("write_summary(path, out_path)",
                          'out_path.write_text(json.dumps(summary(path), indent=2) + "\\n", encoding="utf-8")')),
    dict(write_summary=fn("write_summary(path, out_path)", '''
with out_path.open("w", encoding="utf-8") as f:
    json.dump(summary(path), f, indent=2, ensure_ascii=False)''')),
    dict(write_csv=fn("write_csv(path, out_path)", '''
with out_path.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["title", "words"])
    writer.writeheader()
    for title, body in entries(path):
        writer.writerow({"title": title, "words": len(body.split())})''')),
    dict(write_csv=fn("write_csv(path, out_path)", '''
rows = [["title", "words"]]
for title, body in entries(path):
    rows.append([title, len(body.split())])
with open(out_path, "w", newline="", encoding="utf-8") as f:
    csv.writer(f).writerows(rows)''')),
    dict(iter_entries=fn("iter_entries(path)", '''
for pair in entries(path):
    yield pair''')),
    dict(iter_entries=fn("iter_entries(path)", "yield from entries(path)")),
    dict(iter_entries=fn("iter_entries(path)", '''
found = []
for line in read_journal(path).splitlines():
    if line.startswith("## "):
        found.append([line[3:].strip(), []])
    elif found:
        found[-1][1].append(line)
for title, lines in found:
    yield title, "\\n".join(lines).strip()''')),
    dict(summarise_folder=fn("summarise_folder(folder)", '''
result = {}
for path in sorted(folder.iterdir()):
    if path.suffix == ".md" and path.is_file():
        result[path.name] = summary(folder / path.name)
return result''')),
])
def test_other_correct_solutions_pass(learner, code):
    start(learner, "python-files")
    python_files.write(learner, **code)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


# ---- the lesson: steps a beginner can follow word for word ---------------------------------

def lesson_part(start, level="##"):
    """The lesson text from the heading `start` up to the next heading of the same level."""
    text = (MODULE / "lesson.md").read_text()
    begin = text.index(f"\n{level} {start}\n")
    end = text.find(f"\n{level} ", begin + 1)
    return text[begin:end if end != -1 else None]


def code_blocks(text):
    return re.findall(r"```\w*\n(.*?)```", text, re.DOTALL)


def test_task3_steps_make_found_before_looping_over_it():
    steps = lesson_part("Task 3: Summarise the journal as JSON", "###")
    assert "found = entries(path)" in steps
    assert steps.index("found = entries(path)") < steps.index("for title, body in found:")
    assert "words = words + count" in steps
    assert 'with open(out_path, "w", encoding="utf-8") as f:' in steps


def test_task4_steps_spell_out_every_line():
    steps = lesson_part("Task 4: Save the entries as CSV", "###")
    for line in ('with open(out_path, "w", newline="", encoding="utf-8") as f:',
                 "writer = csv.writer(f)", "for title, body in entries(path):",
                 "writer.writerow([title, len(body.split())])"):
        assert line in steps


def test_json_example_doesnt_reuse_the_project_function_name():
    json_part = lesson_part("JSON")
    for code in code_blocks(json_part):
        assert not re.search(r"^\s*summary\s*=", code, re.MULTILINE), code
        assert "json.dump(summary," not in code, code
    assert "Object of type function is not JSON serializable" in json_part


def test_write_examples_open_out_path_never_the_input():
    for part in ("JSON", "CSV"):
        writes = [m for code in code_blocks(lesson_part(part))
                  for m in re.findall(r'open\((\w+), "w"', code)]
        assert writes and set(writes) == {"out_path"}, (part, writes)


def test_lesson_says_how_to_get_the_sample_journal_back():
    lesson = (MODULE / "lesson.md").read_text()
    assert "cp modules/python-files/starter/journal.md work/python-files/journal.md" in lesson
    assert (MODULE / "starter/journal.md").is_file()


# ---- the file-watching run: when it can't finish, the checks it feeds must fail -------------

WATCHED = 'if __name__ == "learner_watched":  # only in the run that watches open()\n'


def only_when_watched(code, name, failure):
    """`code` for function `name`, but doing `failure` first in the watched run only."""
    head = f"def {name}("
    first, rest = code.split(":\n", 1)
    assert first.lstrip("\n").startswith(head)
    return f"{first}:\n    {WATCHED}        {failure}\n{rest}"


@pytest.mark.parametrize("name, code, failure, why", [
    ("read_journal", READ, "exit()", "it called exit()"),
    ("write_summary", WRITE, 'raise RuntimeError("only when watched")', "RuntimeError: only when watched"),
    ("write_csv", CSV, "import os; os._exit(1)", "it stopped before it finished"),
])
def test_a_watch_that_cant_finish_fails_its_checks(learner, name, code, failure, why):
    start(learner, "python-files")
    python_files.write(learner, **{name: only_when_watched(code, name, failure)})
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert f"I couldn't check how {name}() opens files" in r.stdout, r.stdout
    assert why in r.stdout and "python -i work/python-files/solution.py" in r.stdout, r.stdout


def test_csv_checks_that_watch_fail_when_the_watch_dies(learner):
    """Both the newline="" (Windows) check and the UTF-8/closing check rely on the watch."""
    start(learner, "python-files")
    python_files.write(learner, write_csv=only_when_watched(CSV, "write_csv", "import os; os._exit(1)"))
    r = check(learner)
    assert re.search(r"✗ write_csv\(\) opens the file with newline=", r.stdout), r.stdout
    assert re.search(r"✗ write_csv\(\) writes UTF-8 and closes the file", r.stdout), r.stdout


def test_a_watch_that_takes_too_long_fails_its_checks(learner):
    checks = learner / "modules/python-files/tests/_checks.py"
    text = checks.read_text()
    assert "WATCH_SECONDS = 30" in text
    checks.write_text(text.replace("WATCH_SECONDS = 30", "WATCH_SECONDS = 2"))
    start(learner, "python-files")
    python_files.write(learner, write_csv=only_when_watched(CSV, "write_csv", "while True: pass"))
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "I couldn't check how write_csv() opens files: it took longer than 2 seconds" in r.stdout, r.stdout


def run_lesson_examples(blocks, namespace):
    """Run a lesson's python blocks in order: plain ones as code, `>>>` ones as examples."""
    for code in blocks:
        if code.lstrip().startswith(">>>"):
            test = doctest.DocTestParser().get_doctest(code, namespace, "lesson", None, 0)
            runner = doctest.DocTestRunner(verbose=False)
            runner.run(test, clear_globs=False)
            namespace.update(test.globs)  # the next example sees what this one made
            assert runner.failures == 0, f"a lesson example doesn't run as shown:\n{code}"
        else:
            exec(code, namespace)  # noqa: S102 - the lesson's own code


def python_blocks(text):
    return re.findall(r"```python\n(.*?)```", text, re.DOTALL)


def test_generator_lesson_examples_run_as_shown(tmp_path, monkeypatch):
    folder = tmp_path / "work/python-files"
    folder.mkdir(parents=True)
    (folder / "journal.md").write_text((MODULE / "starter/journal.md").read_text(encoding="utf-8"),
                                       encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    namespace = {}
    exec(python_files.SOLUTION, namespace)  # noqa: S102 - our own reference code
    section = lesson_part("Generators: one item at a time")
    assert len(python_blocks(section)) >= 8
    run_lesson_examples(python_blocks(section), namespace)
    task = lesson_part("Task 6: Stream the entries one at a time", "###")
    run_lesson_examples(python_blocks(task)[:1], namespace)
    assert list(namespace["iter_entries"](namespace["SAMPLE"])) == namespace["entries"](namespace["SAMPLE"])


def test_generator_section_teaches_yield_used_up_list_and_batched():
    section = lesson_part("Generators: one item at a time")
    for needle in ("yield", "used up after one pass", "list(", "itertools.batched"):
        assert needle in section, needle
