"""python-pydantic: the module's checks, driven through the CLI.

Each mistake variant keeps every other part correct (via python_pydantic.write), so the check
for the mistaken task is the one that fails and explains itself.
"""

import ast
import contextlib
import doctest
import io
import re
import shutil
import textwrap
import traceback
from pathlib import Path

import pytest
from helpers import ROOT, course, load_checks, start
from solutions import python_pydantic
from solutions.python_pydantic import FIELDS, FUNCTIONS, VALIDATORS

MODULE = ROOT / "modules/python-pydantic"

REASONS = FUNCTIONS["reasons"]
LOAD = FUNCTIONS["load_orders"]
EXPORT = FUNCTIONS["clean_export"]


def check(learner):
    return course(learner, "check", "python-pydantic")


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


def checks_module():
    """Import the module's _checks.py, for the fast checks that don't need the CLI."""
    return load_checks(MODULE)


# ---------------------------------------------------------------- the module's files


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 5
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task5_rules_types_cant_express.py"]


def test_no_check_is_ever_skipped():
    """Skipped tests count as passed in the grader, so the checks must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert not re.search(r"\bskip(if)?\(|mark\.skip|xfail", f.read_text()), f.name


def test_starter_matches_the_reference():
    starter = ast.parse((MODULE / "starter/solution.py").read_text())
    functions = [n.name for n in starter.body if isinstance(n, ast.FunctionDef)]
    assert functions == list(FUNCTIONS)
    for fn in (n for n in starter.body if isinstance(n, ast.FunctionDef)):
        # The learner adds the type hints: the starter's def lines have none.
        assert fn.returns is None and all(a.annotation is None for a in fn.args.args), fn.name
    classes = [n for n in starter.body if isinstance(n, ast.ClassDef)]
    assert [c.name for c in classes] == ["Order"]
    assert all(isinstance(s, ast.Expr) for s in classes[0].body)  # only a docstring: no fields yet
    reference = ast.parse(python_pydantic.SOLUTION)
    imports = [ast.unparse(n) for n in reference.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert imports == [ast.unparse(n) for n in starter.body if isinstance(n, (ast.Import, ast.ImportFrom))]


def test_lesson_headings_that_course_testing_links_to_exist():
    lesson = (MODULE / "lesson.md").read_text()
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", lesson, re.MULTILINE), heading


def lesson_examples(lesson):
    """The lesson's runnable Python, in order, up to its project: (kind, code, line number).

    A ```python block with >>> lines is a prompt session (run as a doctest); one without is
    code for a file (run as it is). Other blocks are terminal commands or shown output.
    """
    text = lesson.split("\n## Your project")[0]
    for m in re.finditer(r"^```python\n(.*?)^```", text, re.MULTILINE | re.DOTALL):
        code = m.group(1)
        line = text[:m.start()].count("\n") + 1
        yield ("prompt" if code.lstrip().startswith(">>>") else "file"), code, line


def prompt_output(source, namespace):
    """What the >>> prompt shows for one example: printed text and echoed values, then the
    error, with its traceback lines shortened to `  ...` as in the lesson."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            exec(compile(source, "<stdin>", "single"), namespace)  # noqa: S102 - our own lesson
    except Exception as exc:  # noqa: BLE001 - the lesson shows some errors on purpose
        return (out.getvalue() + "Traceback (most recent call last):\n  ...\n"
                + "".join(traceback.format_exception_only(type(exc), exc)))
    return out.getvalue()


def test_lesson_examples_run_exactly_as_shown():
    """Every example before the project runs, at one shared prompt, with the output shown."""
    lesson = (MODULE / "lesson.md").read_text()
    namespace = {"__name__": "__main__"}
    checker = doctest.OutputChecker()
    for kind, code, line in lesson_examples(lesson):
        if code.startswith("# practice.py"):
            continue  # the catch-up file: tested on its own below
        if kind == "file":
            exec(compile(code, f"lesson.md:{line}", "exec"), namespace)  # noqa: S102 - our own lesson
            continue
        for example in doctest.DocTestParser().get_examples(code):
            got = prompt_output(example.source, namespace)
            assert checker.check_output(example.want, got, 0), (
                f"lesson.md line {line + example.lineno + 1}:\n{example.source}"
                f"--- the lesson shows:\n{example.want}--- Python shows:\n{got}")


def test_lesson_project_prompt_examples_run_as_shown(tmp_path):
    """The >>> examples in "Your project" give what the reference solution really gives.

    Task 5's examples run with the validators; the others without, as a learner meets them.
    """
    project = (MODULE / "lesson.md").read_text().split("\n## Your project")[1]
    before, task5 = project.split("\n### Task 5")
    checker = doctest.OutputChecker()
    shutil.copy(MODULE / "starter/orders.jsonl", tmp_path / "orders.jsonl")
    for part, code in [(before, python_pydantic.REQUIRED_ONLY), (task5, python_pydantic.SOLUTION)]:
        namespace = {"__name__": "__main__", "__file__": str(tmp_path / "solution.py")}
        exec(code, namespace)  # noqa: S102 - our own reference code
        blocks = re.findall(r"^ *```\w*\n(.*?)^ *```", part, re.MULTILINE | re.DOTALL)
        examples = [textwrap.dedent(b) for b in blocks if b.lstrip().startswith(">>>")]
        assert examples
        for block in examples:
            for example in doctest.DocTestParser().get_examples(block):
                if example.source.strip() == "exit()":
                    continue
                got = prompt_output(example.source, namespace)
                assert checker.check_output(example.want, got, 0), (
                    f"{example.source}--- the lesson shows:\n{example.want}--- Python shows:\n{got}")


def run_examples(code_blocks, namespace):
    checker = doctest.OutputChecker()
    for kind, code, line in code_blocks:
        if code.startswith("# practice.py"):
            continue
        if kind == "file":
            exec(compile(code, f"lesson.md:{line}", "exec"), namespace)  # noqa: S102 - our own lesson
            continue
        for example in doctest.DocTestParser().get_examples(code):
            got = prompt_output(example.source, namespace)
            assert checker.check_output(example.want, got, 0), (
                f"lesson.md line {line + example.lineno + 1}:\n{example.source}"
                f"--- the lesson shows:\n{example.want}--- Python shows:\n{got}")


@pytest.mark.parametrize("section", ["Rules with Field", "ValidationError", "Reading a ValidationError",
                                     "From dictionaries and JSON text", "Back to plain data: model_dump",
                                     "Nested models, lists and fixed choices",
                                     "Validate at the boundary", "JSON Lines",
                                     "One bad line shouldn't stop the rest", "Rules of your own: validators"])
def test_each_later_section_runs_after_a_restart_with_practice_py(section):
    """A learner who lost their session, pasted practice.py, and carried on from this section."""
    lesson = (MODULE / "lesson.md").read_text()
    practice = next(code for _, code, _ in lesson_examples(lesson) if code.startswith("# practice.py"))
    namespace = {"__name__": "__main__"}
    exec(practice, namespace)  # noqa: S102 - our own lesson
    start = lesson.index(f"\n## {section}\n")
    end = lesson.index("\n## ", start + 1)
    blocks = list(lesson_examples("\n" * lesson[:start].count("\n") + lesson[start:end]))
    assert blocks, section
    run_examples(blocks, namespace)


def test_hint_headings_quote_real_check_messages():
    """A hint titled with a quoted message must be findable from a real failure."""
    hints = (MODULE / "hints.md").read_text()
    checks = "".join(f.read_text() for f in (MODULE / "tests").glob("*.py"))
    checks = checks.replace('\\"', '"').replace("\\'", "'")
    # The messages the mistake tests prove a learner really sees, dynamic parts filled in.
    checks += "".join(text for entry in [*MISTAKES.values(), *OPTIONAL_MISTAKES.values()]
                      for text in entry[1:])
    for summary in re.findall(r"<summary>(.*?)</summary>", hints):
        for quoted in re.findall(r'"([^"]+)"', summary):
            quoted = quoted.replace("&gt;", ">").replace("&lt;", "<")
            # A "field: message" quote is built from Pydantic's own message at run time.
            message = quoted.split(": ", 1)[-1]
            assert quoted in checks or message in (MODULE / "lesson.md").read_text(), quoted


def test_lesson_catch_up_file_runs_and_matches_the_lesson():
    """practice.py gives the same Ticket as the lesson's Rules with Field section."""
    lesson = (MODULE / "lesson.md").read_text()
    practice = next(code for _, code, _ in lesson_examples(lesson) if code.startswith("# practice.py"))
    namespace = {"__name__": "practice"}
    exec(practice, namespace)  # noqa: S102 - our own lesson
    ticket = namespace["Ticket"].model_validate({"film": "Alien", "seats": "2", "day": "2026-03-01"})
    assert repr(ticket) == "Ticket(film='Alien', seats=2, day=datetime.date(2026, 3, 1), note=None)"
    rules = lesson.split("## Rules with Field")[1].split("```python")[1]
    for field in ("film: str = Field(min_length=1)", "seats: int = Field(gt=0)", "day: date",
                  "note: str | None = None"):
        assert field in practice and field in rules, field


def test_lesson_project_examples_match_the_reference(tmp_path):
    """The project examples in the lesson are what the reference solution really gives."""
    lesson = (MODULE / "lesson.md").read_text()
    data = MODULE / "starter/orders.jsonl"
    for code, label in [(python_pydantic.REQUIRED_ONLY, "required"), (python_pydantic.SOLUTION, "all")]:
        namespace = {"__name__": "solution", "__file__": str(tmp_path / "solution.py")}
        exec(code, namespace)  # noqa: S102 - our own reference code
        orders, report = namespace["load_orders"](data)
        for entry in report:
            assert entry in lesson, (label, entry)
        assert f"{len(orders)} good orders" in lesson, label
    namespace = {"__name__": "solution", "__file__": str(tmp_path / "solution.py")}
    exec(python_pydantic.REQUIRED_ONLY, namespace)  # noqa: S102 - Task 4 comes before Task 5
    namespace["clean_export"](data, tmp_path / "clean.jsonl")
    for saved in (tmp_path / "clean.jsonl").read_text().splitlines():
        assert saved in lesson, saved


# ---------------------------------------------------------------- the whole module, through the CLI


def test_unwritten_starter_is_explained(learner):
    start(learner, "python-pydantic")
    r = check(learner)
    assert r.returncode == 1
    assert "Order has no fields yet. Task 1 asks you to list them" in r.stdout, r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, "python-pydantic")
    python_pydantic.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 5 (optional): Rules types can't express" in r.stdout, r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, "python-pydantic")
    python_pydantic.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "4/4 tasks done" in r.stdout, r.stdout
    assert "✗ Task 5 (optional)" in r.stdout, r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, "python-pydantic")
    python_pydantic.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "stopped after the first bad line" in r.stdout, r.stdout


def fields(old, new):
    return dict(fields=swap(FIELDS, old, new))


def reasons(old, new):
    return dict(reasons=swap(REASONS, old, new))


def load(old, new):
    return dict(load_orders=swap(LOAD, old, new))


def export(old, new):
    return dict(clean_export=swap(EXPORT, old, new))


def validators(old, new):
    return dict(validators=swap(VALIDATORS, old, new))


PLAIN_ORDER = '''

class Order:
    """One order from the partner's export."""
''' + FIELDS

MISTAKES = {
    # Task 1
    "order_missing": (dict(Order="\n"), "Your file has no Order class any more"),
    "order_no_fields": (dict(fields="", validators=""), "Order has no fields yet"),
    "order_dataclass": (dict(Order="\nfrom dataclasses import dataclass\n\n@dataclass" + PLAIN_ORDER),
                        "That rule comes from @dataclass"),
    "order_dataclass_no_rules": (dict(Order="\nfrom dataclasses import dataclass\n\n@dataclass" + PLAIN_ORDER.replace(" = Field(min_length=1)", "").replace(" = Field(gt=0)", ""), validators=""),
                                 "Order is a dataclass"),
    "order_plain_class": (dict(Order=PLAIN_ORDER), "Order must be a Pydantic model"),
    "order_id_as_text": (fields("order_id: int", "order_id: str"),
                         "order_id holds a whole number in the export", "order_id: int"),
    "ordered_on_as_text": (fields("ordered_on: date", "ordered_on: str"),
                           "kept ordered_on as the text '2026-03-01'"),
    "quantity_as_text": (fields("quantity: int = Field(gt=0)", "quantity: str = Field(min_length=1)"),
                         "kept quantity as the text '2'"),
    "ordered_on_datetime": (dict(fields=swap(FIELDS, "ordered_on: date", "ordered_on: datetime"),
                                 header=python_pydantic.HEADER + "from datetime import datetime\n"),
                            "use date, not datetime"),
    "shipped_no_default": (fields("shipped_on: date | None = None", "shipped_on: date | None"),
                           "only says None is ALLOWED"),
    "shipped_not_optional": (fields("shipped_on: date | None = None", "shipped_on: date = None"),
                             "shipped_on holds a date, or None"),
    "field_typo": (fields("quantity: int", "quantiy: int"), "Missing: quantity", "Not expected: quantiy"),
    "fields_out_of_order": (fields("    order_id: int\n    email: str\n", "    email: str\n    order_id: int\n"),
                            "List them in the same order as the export"),
    "own_init": (dict(validators="\n    def __init__(self, **data):\n        super().__init__(**data)\n"),
                 "Delete it: BaseModel writes __init__ for you"),
    "field_without_type": (fields("quantity: int = Field(gt=0)", "quantity = Field(gt=0)"),
                           "Every field of a model needs a type hint"),
    "email_str_type": (dict(fields=swap(FIELDS, "email: str", "email: EmailStr"),
                            header=python_pydantic.HEADER + "from pydantic import EmailStr\n"),
                       "EmailStr needs an extra package"),
    "class_config": (dict(validators="\n    class Config:\n        frozen = False\n"),
                     "Support for class-based `config` is deprecated"),
    # Task 2
    "no_quantity_rule": (fields("quantity: int = Field(gt=0)", "quantity: int"),
                         "Put the rule in the model itself", "quantity: int = Field(gt=0)",
                         "was accepted, but quantity=-2 is wrong"),
    "quantity_ge": (fields("Field(gt=0)", "Field(ge=0)"), "gt means \"greater than\""),
    "no_item_rule": (fields("item: str = Field(min_length=1)", "item: str"),
                     "item='' is wrong", "item: str = Field(min_length=1)"),
    "reasons_no_hints": (reasons("def reasons(error: ValidationError) -> list[str]:", "def reasons(error):"),
                         "reasons() has no type hints yet"),
    "reasons_renamed_param_wrong_hint": (
        dict(reasons=swap(swap(REASONS, "def reasons(error: ValidationError)", "def reasons(err: str)"),
                          "in error.errors():", "in err.errors():")),
        "The hint on reasons()'s parameter err is str, but it should be ValidationError"),
    "reasons_renamed_param_no_hint": (
        dict(reasons=swap(swap(REASONS, "def reasons(error: ValidationError)", "def reasons(err)"),
                          "in error.errors():", "in err.errors():")),
        "reasons()'s parameter err has no type hint"),
    "reasons_plain_list_hint": (reasons("-> list[str]:", "-> list:"),
                                "reasons() says it gives back list, but it gives back list[str]"),
    "reasons_prints": (dict(reasons=swap(swap(REASONS, "found.append(f\"{where}: {problem['msg']}\")",
                                              "print(f\"{where}: {problem['msg']}\")"),
                                         "    return found\n", "")),
                       "printed the problems and gave back None"),
    "reasons_whole_text": (dict(reasons="\n\ndef reasons(error: ValidationError) -> list[str]:\n    return str(error)\n"),
                           "gave back one long text"),
    "reasons_raw_dicts": (dict(reasons="\n\ndef reasons(error: ValidationError) -> list[str]:\n    return error.errors()\n"),
                          "Pydantic's own dictionaries"),
    "reasons_tuple_loc": (reasons("where = \".\".join([str(part) for part in problem[\"loc\"]])", "where = problem[\"loc\"]"),
                          "loc is a tuple"),
    "reasons_empty_loc": (dict(reasons='''

def reasons(error: ValidationError) -> list[str]:
    found = []
    for problem in error.errors():
        where = ".".join([str(part) for part in problem["loc"]])
        found.append(f"{where}: {problem['msg']}")
    return found
'''), "When loc is empty"),
    "reasons_return_in_loop": (reasons("    return found\n", "        return found\n"), "gave back only 1 of the 4 problems"),
    "reasons_type_not_msg": (reasons("{problem['msg']}\")\n        else", "{problem['type']}\")\n        else"),
                             "That's problem[\"type\"]"),
    "reasons_no_field": (reasons("found.append(f\"{where}: {problem['msg']}\")", "found.append(problem['msg'])"),
                         "without the fields"),
    "reasons_errors_not_called": (reasons("in error.errors():", "in error.errors:"), "call it, with brackets"),
    "reasons_attribute": (reasons("problem['msg']}\")\n        else", "problem.msg}\")\n        else"),
                          "use square brackets"),
    # Task 3
    "load_no_hints": (load("def load_orders(path: Path) -> tuple[list[Order], list[str]]:", "def load_orders(path):"),
                      "load_orders() has no type hints yet"),
    # The partner's real export must give the lesson's answer, whatever the extra rules are.
    "export_extra_rule_refuses_a_good_order": (
        fields("quantity: int = Field(gt=0)", "quantity: int = Field(gt=0, lt=4)"),
        "refused order 1011 (line 12 of the file), but it's a good order",
        "an extra rule that's too strict"),
    "export_fractional_quantity_accepted": (
        dict(validators='''
    @field_validator("quantity", mode="before")
    @classmethod
    def whole_number(cls, value):
        return int(float(value))
'''),
        "accepted order 1009 (line 10 of the file), but it's a bad order",
        "a rule is missing from Order"),
    "load_try_around_loop": (dict(load_orders='''

def load_orders(path: Path) -> tuple[list[Order], list[str]]:
    orders = []
    report = []
    lines = path.read_text(encoding="utf-8").splitlines()
    try:
        for number, line in enumerate(lines, start=1):
            if line.strip() == "":
                continue
            orders.append(Order.model_validate_json(line))
    except ValidationError as err:
        for reason in reasons(err):
            report.append(f"line {number}: {reason}")
    return orders, report
'''), "stopped after the first bad line"),
    "load_no_try": (dict(load_orders='''

def load_orders(path: Path) -> tuple[list[Order], list[str]]:
    orders = []
    lines = path.read_text(encoding="utf-8").splitlines()
    for line in lines:
        if line.strip() != "":
            orders.append(Order.model_validate_json(line))
    return orders, []
'''), "stopped with a ValidationError at the first bad line"),
    "load_from_zero": (load("enumerate(lines, start=1)", "enumerate(lines)"), "numbered the lines from 0"),
    "load_counts_only_orders": (dict(load_orders='''

def load_orders(path: Path) -> tuple[list[Order], list[str]]:
    orders = []
    report = []
    number = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() == "":
            continue
        number += 1
        try:
            orders.append(Order.model_validate_json(line))
        except ValidationError as err:
            for reason in reasons(err):
                report.append(f"line {number}: {reason}")
    return orders, report
'''), "wrong line numbers after the blank line"),
    "load_keeps_blank_lines": (load("        if line.strip() == \"\":\n            continue\n", ""),
                               "reported the blank lines as broken JSON"),
    "load_json_loads": (load("orders.append(Order.model_validate_json(line))",
                             "import json\n            orders.append(Order.model_validate(json.loads(line)))"),
                        "json.loads() crashed on a line that isn't valid JSON"),
    # json.loads with the learner's own except: the report's messages differ from the lesson's.
    "load_json_loads_own_except": (dict(load_orders='''

def load_orders(path: Path) -> tuple[list[Order], list[str]]:
    import json

    orders = []
    report = []
    lines = path.read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines, start=1):
        if line.strip() == "":
            continue
        try:
            orders.append(Order.model_validate(json.loads(line)))
        except json.JSONDecodeError as err:
            report.append(f"line {number}: Invalid JSON: {err.msg}")
        except ValidationError as err:
            for reason in reasons(err):
                report.append(f"line {number}: {reason}")
    return orders, report
'''), "Let Pydantic read each line instead of json.loads"),
    "load_json_error_passed_to_reasons": (dict(load_orders='''

def load_orders(path: Path) -> tuple[list[Order], list[str]]:
    import json

    orders = []
    report = []
    lines = path.read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines, start=1):
        if line.strip() == "":
            continue
        try:
            orders.append(Order.model_validate(json.loads(line)))
        except (ValidationError, json.JSONDecodeError) as err:
            for reason in reasons(err):
                report.append(f"line {number}: {reason}")
    return orders, report
'''), "That's the error from json.loads()"),
    "load_except_exception": (load("except ValidationError as err:", "except Exception as err:"),
                              "catches every kind of error"),
    "load_except_value_error": (load("except ValidationError as err:", "except ValueError as err:"),
                                "A ValidationError is a kind of ValueError"),
    "load_whole_error_text": (load("            for reason in reasons(err):\n                report.append(f\"line {number}: {reason}\")",
                                   "            report.append(f\"line {number}: {err}\")"),
                              "put the whole error text in the report"),
    "load_one_entry_per_line": (load("            for reason in reasons(err):\n                report.append(f\"line {number}: {reason}\")",
                                     "            report.append(f\"line {number}: {'; '.join(reasons(err))}\")"),
                                "Add a report line for EACH reason"),
    "load_appends_dicts": (load("orders.append(Order.model_validate_json(line))",
                                "import json\n            data = json.loads(line)\n"
                                "            Order.model_validate(data)\n            orders.append(data)"),
                           "gave back dictionaries in its orders list"),
    "load_shared_lists": (dict(load_orders=swap(swap(LOAD, "def load_orders(path: Path)", "def load_orders(path: Path, orders=[], report=[])"),
                                                "    orders = []\n    report = []\n", "")),
                          "The lists are shared between calls"),
    "load_report_first": (load("return orders, report", "return report, orders"), "gave back the report first"),
    "load_no_return": (load("    return orders, report\n", ""), "gave back None, which means no `return` line ran"),
    "load_parse_raw": (load("Order.model_validate_json(line)", "Order.parse_raw(line)"),
                       "The `parse_raw` method is deprecated"),
    # Task 4
    # Task 5's validators run whenever an Order is made, so a broken one breaks Task 1 too.
    "email_no_return": (validators("        return value\n", ""), "must end by giving back the value"),
    "dates_no_return_self": (validators("        return self\n", ""), "missing its last line: return self"),
    "dates_no_none_check": (validators("self.shipped_on is not None and ", ""),
                            "None can't be compared with a date"),
    "export_no_hints": (export("def clean_export(source: Path, target: Path) -> list[str]:", "def clean_export(source, target):"),
                        "clean_export() has no type hints yet"),
    "export_json_dumps": (export("order.model_dump_json()", "json.dumps(order.model_dump())")
                          | {"header": python_pydantic.HEADER + "import json\n"},
                          "json.dumps() doesn't know what to do with a date"),
    "export_str": (export("order.model_dump_json()", "str(order)"), "That's str(order)"),
    "export_no_newline": (export(" + \"\\n\")", ")"), "wrote every order on ONE line"),
    "export_indent": (export("model_dump_json()", "model_dump_json(indent=2)"), "spread each order over several lines"),
    "export_no_return": (export("    return report\n", ""), "saved the orders, but gave back None"),
    "export_v1_json": (export("order.model_dump_json()", "order.json()"), "The `json` method is deprecated"),
    "export_writes_source": (export("open(target, \"w\"", "open(source, \"w\""), "didn't make the file clean.jsonl"),
}

# Task 5 is optional: these leave the module passing, but the task's own checks explain them.
OPTIONAL_MISTAKES = {
    "email_not_lowered": (validators("value = value.strip().lower()", "value = value.strip()"),
                          "Write a field validator for email that tidies"),
    "email_type_error": (validators("raise ValueError(\"email", "raise TypeError(\"email"),
                         "Pydantic turns ValueError into a ValidationError"),
    "email_no_dot_check": (validators(" or \".\" not in parts[1]", ""), "'alan@example' isn't an email"),
    "dates_same_day": (validators("self.shipped_on < self.ordered_on", "self.shipped_on <= self.ordered_on"),
                       "shipping on the same day is fine"),
    "v1_validator": (dict(header=python_pydantic.HEADER + "from pydantic import validator\n",
                          validators=swap(VALIDATORS, '@field_validator("email")\n    @classmethod\n', '@validator("email")\n')),
                     "Pydantic V1 style `@validator` validators are deprecated"),
    "no_validators": (dict(validators=""), "Add a field validator for email"),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, message, *wrong = MISTAKES[name]
    start(learner, "python-pydantic")
    python_pydantic.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert message in r.stdout, r.stdout
    for also in wrong:
        assert also in r.stdout, r.stdout  # the rest of the message: the fix is spelled out


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    replace, message = OPTIONAL_MISTAKES[name]
    start(learner, "python-pydantic")
    python_pydantic.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert message in r.stdout, r.stdout
    assert "✗ Task 5 (optional)" in r.stdout, r.stdout


@pytest.mark.parametrize("code", [
    # Other correct ways to write the parts must pass too.
    dict(fields=swap(FIELDS, "shipped_on: date | None = None", "shipped_on: Optional[date] = None"),
         header=python_pydantic.HEADER + "from typing import Optional\n"),
    dict(fields=swap(FIELDS, "quantity: int = Field(gt=0)", "quantity: int = Field(ge=1)")),
    # Field(...) for the default too, and a default built by a function: both are the same field.
    dict(fields=swap(FIELDS, "shipped_on: date | None = None", "shipped_on: date | None = Field(default=None)")),
    dict(fields=swap(FIELDS, "shipped_on: date | None = None",
                     "shipped_on: date | None = Field(default_factory=lambda: None)")),
    dict(reasons='''

def reasons(error: ValidationError) -> list[str]:
    found = []
    for problem in error.errors():
        if problem["loc"]:
            found.append(f"{problem['loc'][0]}: {problem['msg']}")
        else:
            found.append(problem["msg"])
    return found
'''),
    dict(load_orders='''

def load_orders(path: Path) -> tuple[list[Order], list[str]]:
    orders: list[Order] = []
    report: list[str] = []
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                order = Order.model_validate_json(line)
            except ValidationError as err:
                report.extend(f"line {number}: {reason}" for reason in reasons(err))
            else:
                orders.append(order)
    return orders, report
'''),
    # Renamed parameters keep their type hints, so they count as hinted.
    dict(reasons=swap(swap(REASONS, "def reasons(error:", "def reasons(err:"),
                      "in error.errors():", "in err.errors():")),
    dict(load_orders=swap(swap(LOAD, "def load_orders(path:", "def load_orders(file:"),
                          "path.read_text(", "file.read_text(")),
    dict(clean_export=swap(swap(swap(EXPORT, "def clean_export(source: Path, target: Path)",
                                     "def clean_export(src: Path, dst: Path)"),
                                "load_orders(source)", "load_orders(src)"),
                           'open(target, "w"', 'open(dst, "w"')),
    dict(clean_export='''

def clean_export(source: Path, target: Path) -> list[str]:
    orders, report = load_orders(source)
    lines = [json.dumps(order.model_dump(mode="json")) for order in orders]
    target.write_text("\\n".join(lines), encoding="utf-8")
    return report
''', header=python_pydantic.HEADER + "import json\n"),
    dict(validators='''
    @field_validator("email")
    @classmethod
    def tidy_email(cls, value: str) -> str:
        value = value.strip().lower()
        name, at, domain = value.partition("@")
        if not name or not at or "@" in domain or "." not in domain:
            raise ValueError("email must look like name@example.com")
        return value

    @model_validator(mode="after")
    def check_dates(self):
        if self.shipped_on and self.shipped_on < self.ordered_on:
            raise ValueError("shipped_on can't be before ordered_on")
        return self
'''),
])
def test_other_correct_solutions_pass(learner, code):
    start(learner, "python-pydantic")
    python_pydantic.write(learner, **code)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


def test_task_5_half_done_does_not_fail_the_required_tasks(learner):
    """Only the email rule written: the partner's export gives 1006 refused, and Task 3 still passes."""
    start(learner, "python-pydantic")
    python_pydantic.write(learner, validators=VALIDATORS.split("\n    @model_validator")[0] + "\n")
    r = check(learner)
    assert r.returncode == 0 and "✗ Task 3" not in r.stdout, r.stdout


# ---------------------------------------------------------------- _checks.py on its own


def test_hint_names_are_shown_the_way_the_learner_writes_them():
    c = checks_module()

    class Order:
        pass

    assert c.hint_name(list[str]) == "list[str]"
    assert c.hint_name(tuple[list[Order], list[str]]) == "tuple[list[Order], list[str]]"
    assert c.hint_name(Path) == "Path"
    assert c.hint_name(list) == "list"


def test_every_link_in_the_checks_points_at_a_real_heading():
    c = checks_module()
    headings = (MODULE / "lesson.md").read_text()
    anchors = {re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-")
               for h in re.findall(r"^#{1,6}\s+(.+)$", headings, re.MULTILINE)}
    links = [v for v in vars(c).values() if isinstance(v, str) and v.startswith("lesson.md#")]
    assert links
    for link in links:
        assert link.split("#")[1] in anchors, link

