"""python-testing: the module's checks, driven through the CLI.

The learner writes tests, so each scenario writes a test_shop.py (from the reference snippets
in solutions.python_testing) and checks which behaviours the course says slipped through.
The UI only expands the next unfinished task, so each scenario passes the tasks before the one
it is about.
"""

import ast
import re
import subprocess
import sys

import pytest
from helpers import ROOT, course, start
from solutions import python_testing as ref
from solutions.python_testing import REQUIRED, TESTS

MODULE = ROOT / "modules/python-testing"
SLUG = "python-testing"


def check(learner):
    return course(learner, "check", SLUG)


def checks_module():
    """Import the module's _checks.py, for the fast checks that don't need the CLI."""
    sys.path.insert(0, str(MODULE / "tests"))
    try:
        import _checks
    finally:
        sys.path.pop(0)
    return _checks


# ---------------------------------------------------------------- static checks (fast)


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"


def test_only_task_files_are_test_files():
    """Anything else named test_*.py in the module's tests/ would be graded as a task."""
    names = sorted(p.name for p in (MODULE / "tests").glob("test_*.py"))
    assert all(re.match(r"test_task\d+_", n) for n in names), names


def test_every_planted_bug_changes_exactly_one_line(monkeypatch):
    monkeypatch.setenv("COURSE_MODULE_DIR", str(MODULE))
    c = checks_module()
    correct = c.correct_source()
    assert correct != c.given_source()
    for name in c.MUTANTS:
        assert c.mutant_source(name) != correct, name
        assert name in c.SLIPPED, f"{name} has no slipped-through message"
    assert set(c.SLIPPED) == set(c.MUTANTS)


def test_messages_never_show_planted_code(monkeypatch):
    monkeypatch.setenv("COURSE_MODULE_DIR", str(MODULE))
    c = checks_module()
    for name, (_, new) in c.MUTANTS.items():
        behaviour, advice, _ = c.SLIPPED[name]
        for line in new.strip().splitlines():
            assert line.strip() not in behaviour + advice, name


def run_reference_tests(tmp_path, shop_source):
    """Run the full reference test_shop.py against one version of shop.py."""

    (tmp_path / "shop.py").write_text(shop_source)
    ref_file = ref.HEADER + "".join("\n" + t for t in TESTS.values())
    (tmp_path / "test_shop.py").write_text(ref_file)
    (tmp_path / "pytest.ini").write_text("[pytest]\n")
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider",
                           "test_shop.py"], cwd=tmp_path, capture_output=True, text=True).returncode


def test_reference_tests_pass_on_correct_and_fail_on_every_planted_bug(monkeypatch, tmp_path):
    monkeypatch.setenv("COURSE_MODULE_DIR", str(MODULE))
    c = checks_module()
    assert run_reference_tests(tmp_path, c.correct_source()) == 0
    assert run_reference_tests(tmp_path, c.given_source()) == 1
    for name in c.MUTANTS:
        assert run_reference_tests(tmp_path, c.mutant_source(name)) == 1, name


def test_lesson_spec_examples_hold(monkeypatch):
    """The values the lesson, hints and messages promise are what a correct shop.py gives."""
    monkeypatch.setenv("COURSE_MODULE_DIR", str(MODULE))
    shop = {}
    exec(checks_module().correct_source(), shop)  # noqa: S102 - our own reference code
    assert shop["price_with_tax"](1000) == 1200
    assert shop["price_with_tax"](999) == 1199
    assert shop["apply_discount"](2000, 25) == 1500
    assert shop["apply_discount"](2000, 0) == 2000
    assert shop["apply_discount"](2000, 100) == 0
    assert shop["cart_total"]([(250, 4), (1000, 1)]) == 2000
    assert shop["cart_total"]([(250, 4)]) == 1000
    assert shop["cart_total"]([]) == 0
    assert shop["shipping"](5000) == 0 and shop["shipping"](4999) == 499
    for bad in (150, -10, 101, -1):
        with pytest.raises(ValueError):
            shop["apply_discount"](2000, bad)


# ---------------------------------------------------------------- through the CLI


def test_unstarted_test_file_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "Task 1: Test the price with tax" in r.stdout
    assert "test_shop.py has no tests yet" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    ref.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 6 (optional): Test many prices at once" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    ref.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "has no parametrized test yet" in r.stdout


def test_a_test_that_always_passes_catches_nothing(learner):
    start(learner, SLUG)
    ref.write_raw(learner, "def test_nothing():\n    assert True\n")
    r = check(learner)
    assert r.returncode == 1
    assert "✓ Task 1" not in r.stdout
    assert "price_with_tax() adds no tax at all" in r.stdout
    for task in (2, 3, 4, 5):
        assert f"✓ Task {task}" not in r.stdout


# (snippets to leave out, message expected in the output). Every scenario passes the tasks
# before the one it's about, so that task is the expanded one.
WEAK = {
    "no_discount_test": (
        ["discount", "zero", "hundred"],
        "apply_discount() gives back the amount taken off instead of the new price",
    ),
    "no_quantity_test": (["quantity"], "cart_total() ignores the quantity"),
    "single_items_only": (["every_item"], "cart_total() only counts the last item"),
    "no_empty_cart": (["empty"], "cart_total() crashes on an empty cart"),
    "no_zero_discount": (["zero"], "apply_discount() refuses a 0% discount"),
    "no_full_discount": (["hundred"], "apply_discount() refuses a 100% discount"),
    "no_upper_limit": (["over_100"], "a discount over 100% (and gives back a negative price)"),
    "no_lower_limit": (["negative"], "apply_discount() accepts a negative discount"),
    "no_shipping_tests": (["shipping"], "don't reveal its bug yet"),
}


@pytest.mark.parametrize("scenario", WEAK)
def test_too_weak_tests_say_what_slipped_through(learner, scenario):
    left_out, message = WEAK[scenario]
    start(learner, SLUG)
    ref.write_tests(learner, *[n for n in REQUIRED if n not in left_out])
    ref.fix_shop(learner)
    r = check(learner)
    assert r.returncode == 1
    assert message in r.stdout, r.stdout


def test_fifty_percent_discount_test_is_too_weak(learner):
    start(learner, SLUG)
    weak = '''
def test_half_price():
    assert apply_discount(2000, 50) == 1000
'''
    ref.write_tests(learner, "tax", "quantity", "every_item", extra=weak)
    r = check(learner)
    assert "gives back the amount taken off" in r.stdout and "Avoid 50%" in r.stdout, r.stdout


def test_unfixed_shop_is_explained(learner):
    start(learner, SLUG)
    ref.write_tests(learner, *REQUIRED)
    r = check(learner)
    assert r.returncode == 1
    assert "✓ Your tests reveal the bug in the shop.py you were given" in r.stdout
    assert "shipping(5000) in your shop.py gives back 499" in r.stdout
    assert "Your tests fail on your own shop.py" in r.stdout
    assert "test_order_of_exactly_5000_ships_free" in r.stdout


def test_other_changes_to_shop_are_explained(learner):
    start(learner, SLUG)
    ref.solve_required(learner)
    shop = learner / ref.WORK / "shop.py"
    shop.write_text(shop.read_text().replace("round(price * 1.2)", "round(price * 1.25)"))
    r = check(learner)
    assert r.returncode == 1
    assert "price_with_tax(1000) in your shop.py gives back 1250" in r.stdout
    assert "put price_with_tax() back the way it was" in r.stdout


def test_a_test_that_fails_on_correct_code_is_named(learner):
    start(learner, SLUG)
    wrong = '''
def test_wrong_expectation():
    assert price_with_tax(1000) == 1000
'''
    ref.write_tests(learner, "tax", extra=wrong)
    r = check(learner)
    assert r.returncode == 1
    assert "fail on a CORRECT shop.py" in r.stdout
    assert "test_wrong_expectation: assert 1200 == 1000" in r.stdout


def test_raising_without_pytest_raises_is_explained(learner):
    start(learner, SLUG)
    wrong = '''
def test_too_big():
    assert apply_discount(2000, 150) == ValueError
'''
    ref.write_tests(learner, "tax", extra=wrong)
    r = check(learner)
    assert "with pytest.raises(ValueError):" in r.stdout and "test_too_big" in r.stdout, r.stdout


def test_syntax_error_is_explained(learner):
    start(learner, SLUG)
    ref.write_raw(learner, "from shop import price_with_tax\n\ndef test_tax()\n    assert price_with_tax(1000) == 1200\n")
    r = check(learner)
    assert r.returncode == 1
    assert "syntax error on line 3" in r.stdout


def test_misspelt_import_is_explained(learner):
    start(learner, SLUG)
    ref.write_raw(learner, "from shop import price_with_taxes\n\ndef test_tax():\n    assert price_with_taxes(1000) == 1200\n")
    r = check(learner)
    assert r.returncode == 1
    assert "it imports price_with_taxes from shop, but shop.py has no function with that name" in r.stdout


def test_missing_import_pytest_is_explained(learner):
    start(learner, SLUG)
    ref.write_raw(learner, "from shop import apply_discount, price_with_tax\n\n"
                  + TESTS["tax"] + TESTS["over_100"])
    r = check(learner)
    assert "Put `import pytest` at the top of the file" in r.stdout, r.stdout


def test_functions_not_named_test_are_explained(learner):
    start(learner, SLUG)
    ref.write_raw(learner, "from shop import price_with_tax\n\ndef check_tax():\n    assert price_with_tax(1000) == 1200\n")
    r = check(learner)
    assert "Rename check_tax so each name starts with test_" in r.stdout


def test_a_test_that_never_ends_is_stopped(learner):
    start(learner, SLUG)
    ref.write_raw(learner, "def test_forever():\n    while True:\n        pass\n")
    # The real limit is 40 s; the check must still finish well inside the 120 s grading limit.
    r = check(learner)
    assert r.returncode == 1
    assert "took longer than 40 seconds" in r.stdout
