"""Check the whole export"""

import contextlib
import io
from pathlib import Path

from _checks import (
    CLEAN, CONTAINERS, FROM_JSON, FUNCTION_TASKS, JSON_LINES, JSON_LOADS_ADVICE, KEEP_GOING, MIXED,
    RULES, TASK3, expect_hints, expect_narrow_except, expected_load, get_function, listed, normal,
    order_model, pristine_export, raised_in, run, solution, uses_json_loads, working_reasons,
    write_lines,
)

from course.testing import expect, fail


def prepare():
    module = solution()
    Order = order_model(module)
    working_reasons(module, Order)
    return Order, get_function(module, "load_orders")


def stopped_at_first_bad_line(exc):
    fail("load_orders() stopped with a ValidationError at the first bad line. One bad line "
         "mustn't stop the rest: put the try / except INSIDE the loop, around the one line that "
         "makes the Order, so the loop carries on to the next line.", see=KEEP_GOING)


def load(func, path):
    what = f"load_orders(Path('{path.name}'))"
    got, printed = run(what, func, path, escaped_validation_error=stopped_at_first_bad_line)
    if got is None:
        if printed:
            fail(f"{what} printed things and gave back None. RETURN the two lists: "
                 "return orders, report", see=TASK3)
        fail(f"{what} gave back None, which means no `return` line ran. After the loop: "
             "return orders, report", see=TASK3)
    if not isinstance(got, (tuple, list)) or len(got) != 2:
        fail(f"{what} gave back {got!r}. Give back two things, the good orders and the report: "
             "return orders, report", see=TASK3)
    orders, report = got
    if isinstance(orders, list) and orders and all(isinstance(o, str) for o in orders) \
            and isinstance(report, list) and not all(isinstance(r, str) for r in report):
        fail(f"{what} gave back the report first. Give back the orders first, then the report: "
             "return orders, report", see=TASK3)
    expect(isinstance(orders, list) and isinstance(report, list),
           f"{what} gave back {got!r}. Both parts should be lists: return orders, report",
           see=TASK3)
    return what, orders, report


def check_orders(what, Order, orders, expected):
    if orders and all(isinstance(o, dict) for o in orders):
        fail(f"{what} gave back dictionaries in its orders list. Append the Order that "
             "Order.model_validate_json(line) gives back, not the raw data.", see=TASK3)
    bad = [o for o in orders if not isinstance(o, Order)]
    if bad:
        fail(f"{what} gave back {bad[0]!r} in its orders list, which isn't an Order. Append the "
             "Order that Order.model_validate_json(line) gives back.", see=TASK3)
    ids = [o.order_id for o in orders]
    want = [o.order_id for o in expected]
    expect(orders == expected,
           f"{what} gave back the orders {ids}, but the good orders are {want}. Each good line "
           "should become one Order in the list, in the order of the file.", see=TASK3)


def explain_report(what, Order, raw, expected, intro, lines=MIXED, func=None):
    """The report for these lines is wrong: recognise the usual mistakes."""
    shown = listed(raw)
    if not all(isinstance(r, str) for r in raw):
        fail(intro + f"{what} gave back the report:\n{shown}\nEach entry should be a text, "
             "like f\"line {number}: {reason}\".", see=TASK3)
    report, expected = normal(raw), normal(expected)

    def variant(**how):
        return normal(expected_load(Order, lines, **how)[1])

    if report == variant(start=0):
        fail(intro + f"{what} numbered the lines from 0:\n{shown}\nPeople count lines from 1, "
             "and so does every editor. Start counting at 1: enumerate(lines, start=1)",
             see=JSON_LINES)
    if report == variant(count_blank=False):
        fail(intro + f"{what} gave the wrong line numbers after the blank line:\n{shown}\nSkip "
             "blank lines, but still COUNT them: they're lines in the file too. Let enumerate() "
             "do the counting, and `continue` past a blank line.", see=JSON_LINES)
    if report in (variant(skip_blank=False), variant(start=0, skip_blank=False)):
        fail(intro + f"{what} reported the blank lines as broken JSON:\n{shown}\nA blank line "
             "isn't an order: skip it. At the top of the loop: if line.strip() == \"\": "
             "continue", see=JSON_LINES)
    if any("validation error" in r for r in report):
        fail(intro + f"{what} put the whole error text in the report:\n{shown}\nUse your "
             "reasons() from Task 2, and add one report line per reason: "
             "f\"line {number}: {reason}\"", see=TASK3)
    first_line = expected[0].split(":")[0] + ":"
    if report and report == expected[:len(report)] and all(r.startswith(first_line) for r in report):
        fail(intro + f"{what} stopped after the first bad line. Its report:\n{shown}\nPut the "
             "try / except INSIDE the loop, around the one line that makes the Order, so the "
             "loop carries on to the next line.", see=KEEP_GOING)
    lines_with_problems = {e.split(":")[0] for e in expected}
    if lines is MIXED and len(report) == len(lines_with_problems) == len(
            {r.split(":")[0] for r in report}):
        fail(intro + f"{what} reported one problem per bad line:\n{shown}\nLine 4 has two "
             "problems. Add a report line for EACH reason: for reason in reasons(err): "
             "report.append(f\"line {number}: {reason}\")", see=TASK3)
    if report and not all(r.startswith("line ") for r in report):
        fail(intro + f"{what} gave back the report:\n{shown}\nStart each entry with the line "
             "number, like this: f\"line {number}: {reason}\". It should be:\n"
             + listed(expected), see=TASK3)
    if func is not None and uses_json_loads(func):
        fail(intro + f"{what} gave back the report:\n{shown}\nIt should be:\n" + listed(expected)
             + "\n" + JSON_LOADS_ADVICE, see=FROM_JSON)
    fail(intro + f"{what} gave back the report:\n{shown}\nIt should be:\n" + listed(expected),
         see=TASK3)


def test_load_orders_has_type_hints():
    """load_orders() says what it takes and gives back, with type hints"""
    module = solution()
    Order = order_model(module)
    func = get_function(module, "load_orders")
    expect_hints(func, {"path": Path}, tuple[list[Order], list[str]],
                 "def load_orders(path: Path) -> tuple[list[Order], list[str]]:", see=CONTAINERS)


def test_a_clean_file_gives_every_order(tmp_path):
    """a file of good lines gives every order, and an empty report"""
    Order, func = prepare()
    path = write_lines(tmp_path / "clean.jsonl", CLEAN)
    what, orders, report = load(func, path)
    expected, _ = expected_load(Order, CLEAN)
    check_orders(what, Order, orders, expected)
    expect(report == [],
           f"{what} gave back the report:\n{listed(report)}\nbut every line in this file is good, "
           "so the report should be empty: []", see=TASK3)


def test_bad_lines_are_reported_with_their_line_numbers(tmp_path):
    """every bad line is reported, with its line number, and the good lines still load"""
    Order, func = prepare()
    path = write_lines(tmp_path / "orders.jsonl", MIXED)
    what, orders, report = load(func, path)
    expected_orders, expected = expected_load(Order, MIXED)
    shown_file = "\n".join(f"  {n}: {text}" for n, text in enumerate(MIXED, start=1))
    intro = f"The file has these lines (1 is the first):\n{shown_file}\n\n"
    if normal(report) != normal(expected):
        explain_report(what, Order, report, expected, intro, func=func)
    check_orders(what, Order, orders, expected_orders)


def test_load_orders_catches_only_validation_errors():
    """load_orders() catches only ValidationError, so bugs still show"""
    module = solution()
    expect_narrow_except(get_function(module, "load_orders"), see=KEEP_GOING)


def test_every_call_starts_fresh(tmp_path):
    """loading the same file twice gives the same answer twice"""
    Order, func = prepare()
    path = write_lines(tmp_path / "orders.jsonl", MIXED)
    what, orders, report = load(func, path)
    first = len(orders), len(report)  # counted now: shared lists would grow on the next call
    what, orders, report = load(func, path)
    second = len(orders), len(report)
    expect(second == first,
           f"The second call of {what} gave back {second[0]} orders and {second[1]} report "
           f"lines; the first gave {first[0]} and {first[1]}. "
           "The lists are shared between calls. Make them new INSIDE the function, at its top: "
           "orders = [] and report = [] (not as default values, like def load_orders(path, "
           "orders=[]), and not outside the function).", see=TASK3)


def test_a_line_that_is_not_an_object(tmp_path):
    """a line of valid JSON that isn't an order is reported too"""
    Order, func = prepare()
    lines = [CLEAN[0], "[1, 2, 3]", "42", CLEAN[1]]
    path = write_lines(tmp_path / "odd.jsonl", lines)
    what, orders, report = load(func, path)
    expected_orders, expected = expected_load(Order, lines)
    if normal(report) != normal(expected):
        intro = ("The file has these lines (1 is the first):\n"
                 + "\n".join(f"  {n}: {t}" for n, t in enumerate(lines, start=1)) + "\n\n")
        if report and all(isinstance(r, str) and "Input should be an object" not in r
                          for r in report) and len(report) < len(expected):
            fail(intro + f"{what} gave back the report:\n{listed(report)}\nIt should be:\n"
                 f"{listed(expected)}\nLet Pydantic read each line, "
                 "Order.model_validate_json(line): it refuses anything that isn't an order, "
                 "with a clear message.", see=FROM_JSON)
        explain_report(what, Order, report, expected, intro, lines, func=func)
    check_orders(what, Order, orders, expected_orders)


# ---------------------------------------------------------------- the partner's real export

# What the lesson says load_orders(HERE / "orders.jsonl") gives: 5 good orders and 7 report lines.
# Task 5 (optional) adds rules that also refuse order 1006 (line 7) and order 1008 (line 9).
REAL_REPORT = [
    "line 3: quantity: Input should be greater than 0",
    "line 4: item: String should have at least 1 character",
    "line 4: ordered_on: Input should be a valid date or datetime, invalid character in year",
    "line 6: email: Field required",
    "line 8: quantity: Input should be a valid integer, unable to parse string as an integer",
    "line 10: quantity: Input should be a valid integer, got a number with a fractional part",
    "line 11: Invalid JSON: EOF while parsing an object at line 1 column 104",
]
ALWAYS_GOOD = {1001: 1, 1002: 2, 1011: 12}  # order_id: line number
ALWAYS_BAD = {  # order_id: (line number, what is wrong with it)
    1003: (3, "quantity is -1, and a quantity must be greater than 0"),
    1004: (4, "item is empty, and ordered_on is 03/02/2026 (not YYYY-MM-DD)"),
    1005: (6, "email is missing"),
    1007: (8, "quantity is the text 'two'"),
    1009: (10, "quantity is 2.5, a number with a fractional part"),
}
OPTIONAL_BAD = {1006: 7, 1008: 9}  # only Task 5's validators refuse these two
ALL_IDS = [1001, 1002, 1006, 1008, 1011]


def report_key(entry):
    """'line 3: quantity: Input should...' -> 'line 3: quantity': which field, not the exact words.

    A rule written another way (ge=1 instead of gt=0) says different words about the same field.
    """
    return ": ".join(str(entry).split(": ")[:2])


def real_export_outcomes():
    """Every (order ids, report keys) that's right: with none, one or both of Task 5's rules."""
    base = [report_key(r) for r in REAL_REPORT]
    outcomes = []
    for refused in [(), (7,), (9,), (7, 9)]:
        keys = list(base)
        for line in refused:
            at = sum(1 for k in keys if int(k.split(":")[0].split()[1]) < line)
            keys.insert(at, f"line {line}: email" if line == 7 else f"line {line}: Value error, "
                        "shipped_on can't be before ordered_on")
        ids = [i for i in ALL_IDS if OPTIONAL_BAD.get(i) not in refused]
        outcomes.append((ids, keys))
    return outcomes


def test_the_partner_export_gives_the_lessons_answer(tmp_path):
    """the partner's real export gives the 5 good orders and the 7 report lines in the lesson"""
    Order, func = prepare()
    path = pristine_export(tmp_path)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            func(path)
    except Exception as exc:  # noqa: BLE001 - load() below explains the ones that are Task 3's
        where = raised_in(exc)
        if where and where not in FUNCTION_TASKS and not isinstance(exc, NotImplementedError):
            return  # a validator of Task 5 (optional) crashed: Task 5's own checks explain it
    what, orders, report = load(func, path)
    ids = [getattr(o, "order_id", None) for o in orders]
    keys = [report_key(r) for r in report if isinstance(r, str)]
    if any(ids == good and keys == want for good, want in real_export_outcomes()):
        return
    about = {}
    for entry in report:
        about.setdefault(str(entry).split(":")[0], []).append(entry)
    for order_id, line in ALWAYS_GOOD.items():
        if order_id not in ids:
            fail(f"{what} refused order {order_id} (line {line} of the file), but it's a good "
                 "order. Its report lines:\n" + listed(about.get(f"line {line}", []))
                 + "\nThat suggests Order has an extra rule that's too strict, like a `lt=` or "
                 "`le=` on a number, a `max_length`, or a validator. Task 1 and Task 2 ask for just "
                 "these rules: item: str = Field(min_length=1) and quantity: int = Field(gt=0).",
                 see=RULES)
    for order_id, (line, why) in ALWAYS_BAD.items():
        if order_id in ids:
            fail(f"{what} accepted order {order_id} (line {line} of the file), but it's a bad "
                 f"order: {why}. That suggests a rule is missing from Order, or it's too loose. "
                 "Check the field's type hint and its Field(...) rule.", see=RULES)
    fail(f"{what} gave back these good orders: {ids}, and this report:\n{listed(report)}\n"
         "The lesson's partner export has the good orders [1001, 1002, 1006, 1008, 1011] and "
         f"this report (the words may differ a little):\n{listed(REAL_REPORT)}\nCompare them: "
         "the line numbers, and the fields, should be the same.", see=TASK3)
