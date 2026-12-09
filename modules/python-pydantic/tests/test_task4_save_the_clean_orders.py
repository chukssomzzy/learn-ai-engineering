"""Save the clean orders"""

import json
from pathlib import Path

from _checks import (
    DUMP, JSON_LINES, KEEP_GOING, MIXED, TASK4, expect_hints, expect_narrow_except, expected_load,
    get_function, listed, normal, order_model, run, solution, working_load_orders, write_lines,
)

from course.testing import expect, fail

DEF_LINE = "def clean_export(source: Path, target: Path) -> list[str]:"


def prepare(tmp_path):
    module = solution()
    Order = order_model(module)
    working_load_orders(module, Order, tmp_path)
    return Order, get_function(module, "clean_export")


def export(func, source, target):
    what = f"clean_export(Path('{source.name}'), Path('{target.name}'))"
    got, printed = run(what, func, source, target)
    return what, got, printed


def saved_lines(what, target, Order, expected_orders):
    """The lines clean_export wrote, checked to be one JSON order per line."""
    expect(target.exists(),
           f"{what} didn't make the file {target.name}. Open the target for writing: "
           "with open(target, \"w\", encoding=\"utf-8\") as f:", see=TASK4)
    text = target.read_text(encoding="utf-8")
    lines = text.splitlines()
    want = [o.model_dump_json() for o in expected_orders]
    if expected_orders and text.strip() == "":
        fail(f"{what} made {target.name}, but it's empty. Write each good order into it: "
             "f.write(order.model_dump_json() + \"\\n\")", see=TASK4)
    if len(lines) == 1 and len(want) > 1 and "}{" in text:
        fail(f"{what} wrote every order on ONE line:\n  {text[:150]}...\nIn JSON Lines, each "
             "order has a line of its own. Put a newline after each one: "
             "f.write(order.model_dump_json() + \"\\n\")", see=JSON_LINES)
    if any(line.strip() in ("{", "}") for line in lines):
        fail(f"{what} spread each order over several lines. In JSON Lines, each order is on ONE "
             "line: write order.model_dump_json() with no indent.", see=JSON_LINES)
    for number, line in enumerate(lines, start=1):
        if line.strip() == "":
            fail(f"Line {number} of {target.name} is blank. Write exactly one line per order: "
                 "f.write(order.model_dump_json() + \"\\n\")", see=JSON_LINES)
        try:
            json.loads(line)
        except json.JSONDecodeError:
            if line.startswith("order_id="):
                why = "That's str(order), the way print() shows an order, not JSON."
            elif line.startswith("Order("):
                why = "That's repr(order), the way the >>> prompt shows an order, not JSON."
            elif line.startswith("{'"):
                why = ("That's a Python dictionary written as text (single quotes, "
                       "datetime.date(...)), not JSON.")
            else:
                why = "That isn't JSON."
            fail(f"Line {number} of {target.name} is:\n  {line[:150]}\n{why} Let Pydantic write "
                 "the JSON: order.model_dump_json()", see=DUMP)
    got = [json.loads(line) for line in lines]
    wanted = [json.loads(w) for w in want]
    if got != wanted:
        ids = [g.get("order_id") if isinstance(g, dict) else g for g in got]
        fail(f"{what} wrote {len(got)} orders to {target.name} (order_id {ids}), but it should "
             f"write the {len(wanted)} good ones, each as order.model_dump_json():\n"
             + listed(want), see=TASK4)
    return lines


def test_clean_export_has_type_hints():
    """clean_export() says what it takes and gives back, with type hints"""
    func = get_function(solution(), "clean_export")
    expect_hints(func, {"source": Path, "target": Path}, list[str], DEF_LINE, see=TASK4)


def test_clean_export_writes_one_line_per_good_order(tmp_path):
    """the good orders are saved, one JSON line each, and the report comes back"""
    Order, func = prepare(tmp_path)
    source = write_lines(tmp_path / "orders.jsonl", MIXED)
    target = tmp_path / "clean.jsonl"
    what, got, printed = export(func, source, target)
    expected_orders, expected = expected_load(Order, MIXED)
    saved_lines(what, target, Order, expected_orders)
    if got is None:
        fail(f"{what} saved the orders, but gave back None" + (" (it printed the report)" if
             printed else "") + ". Give back the report from load_orders(): return report",
             see=TASK4)
    if isinstance(got, tuple) and len(got) == 2:
        fail(f"{what} gave back both the orders and the report. Give back only the report: "
             "return report", see=TASK4)
    expect(normal(got) == normal(expected),
           f"{what} gave back:\n{listed(got if isinstance(got, list) else [got])}\nIt should give "
           f"back the report from load_orders():\n{listed(expected)}", see=TASK4)


def test_the_clean_file_reads_back_with_no_problems(tmp_path):
    """the saved file loads again with load_orders(), with nothing to report"""
    Order, func = prepare(tmp_path)
    source = write_lines(tmp_path / "orders.jsonl", MIXED)
    target = tmp_path / "clean.jsonl"
    what, got, printed = export(func, source, target)
    expected_orders, _ = expected_load(Order, MIXED)
    lines = saved_lines(what, target, Order, expected_orders)
    again, report = expected_load(Order, lines)
    expect(report == [] and again == expected_orders,
           f"Loading {target.name} again gave the report:\n{listed(report)}\nThe saved file "
           "should hold only good orders, written with order.model_dump_json().", see=DUMP)


def test_the_source_file_is_not_changed(tmp_path):
    """the partner's export is left as it was"""
    Order, func = prepare(tmp_path)
    source = write_lines(tmp_path / "orders.jsonl", MIXED)
    before = source.read_text(encoding="utf-8")
    target = tmp_path / "clean.jsonl"
    what, got, printed = export(func, source, target)
    expect(source.read_text(encoding="utf-8") == before,
           f"{what} changed orders.jsonl, the partner's export. Read from source, and open only "
           "target for writing: \"w\" empties a file the moment it opens it. (If your own "
           "work/python-pydantic/orders.jsonl got emptied, copy the original back: cp "
           "modules/python-pydantic/starter/orders.jsonl work/python-pydantic/orders.jsonl)",
           see=TASK4)


def test_an_export_with_no_good_orders(tmp_path):
    """an export with no good orders makes an empty clean file"""
    Order, func = prepare(tmp_path)
    lines = [MIXED[0], MIXED[3]]
    source = write_lines(tmp_path / "bad.jsonl", lines)
    target = tmp_path / "none.jsonl"
    what, got, printed = export(func, source, target)
    expected_orders, expected = expected_load(Order, lines)
    saved_lines(what, target, Order, expected_orders)
    expect(normal(got) == normal(expected), f"{what} gave back:\n{listed(got if isinstance(got, list) else [got])}"
           f"\nIt should give back:\n{listed(expected)}", see=TASK4)


def test_clean_export_catches_only_what_it_expects():
    """clean_export() doesn't hide errors with a broad except"""
    expect_narrow_except(get_function(solution(), "clean_export"), see=KEEP_GOING)
