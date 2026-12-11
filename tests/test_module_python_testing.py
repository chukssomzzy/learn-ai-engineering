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
from helpers import ROOT, course, load_checks, start
from solutions import python_testing as ref
from solutions.python_testing import REQUIRED, TESTS

MODULE = ROOT / "modules/python-testing"
SLUG = "python-testing"


def check(learner):
    return course(learner, "check", SLUG)


def checks_module():
    """Import the module's _checks.py, for the fast checks that don't need the CLI."""
    return load_checks(MODULE)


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
    assert shop["apply_discount"](995, 10) == 895  # rounded down: round() would give 896
    assert shop["cart_total"]([(250, 4), (1000, 1)]) == 2000
    assert shop["cart_total"]([(250, 4)]) == 1000
    assert shop["cart_total"]([]) == 0
    assert shop["shipping"](5000) == 0 and shop["shipping"](4999) == 499
    for bad in (150, -10, 101, -1):
        with pytest.raises(ValueError):
            shop["apply_discount"](2000, bad)


def fixture_section_blocks():
    """The python blocks of the lesson's "Your own fixtures" section, in order."""
    lesson = (MODULE / "lesson.md").read_text()
    section = lesson.split("\n## Your own fixtures\n")[1].split("\n## ")[0]
    return re.findall(r"^```python\n(.*?)^```", section, re.MULTILINE | re.DOTALL)


def run_pytest(folder, *args):
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args],
                          cwd=folder, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)


@pytest.mark.parametrize("shared", [False, True], ids=["fixture_in_the_test_file", "fixture_in_conftest"])
def test_lesson_fixture_examples_run_exactly_as_shown(tmp_path, shared):
    """The section's three blocks run on the practice file: the fixture in test_grades.py first,
    then moved into conftest.py, as the lesson tells the learner to do."""
    scores_test, conftest, scores_file = fixture_section_blocks()
    (tmp_path / "grades.py").write_text((MODULE / "starter/grades.py").read_text())
    (tmp_path / "pytest.ini").write_text("[pytest]\n")
    tests = scores_test
    if shared:
        (tmp_path / "conftest.py").write_text(conftest)
        tests = "def test_average" + scores_test.split("def test_average", 1)[1]  # the fixture is deleted
    (tmp_path / "test_grades.py").write_text(
        "import pytest\n\nfrom grades import average\n\n\n" + tests + "\n\n" + scores_file)
    r = run_pytest(tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "4 passed" in r.stdout, r.stdout


def test_the_section_teaches_yield_and_conftest():
    text = (MODULE / "lesson.md").read_text().split("\n## Your own fixtures\n")[1].split("\n## ")[0]
    for word in ("@pytest.fixture", "conftest.py", "yield", "fresh"):
        assert word in text, word


def test_ai_section_has_the_git_safety_bullets():
    lesson = (MODULE / "lesson.md").read_text().split("\n## Working with AI coding assistants\n")[1].split("\n## ")[0]
    assert "Save your work before the assistant edits" in lesson
    assert "Read `git diff` before you stage" in lesson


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


# ---------------------------------------------------------------- code pytest never runs as a test


# Every Task 2-5 check written as bare lines at the left edge of the file, not inside a test.
TOP_LEVEL = '''
assert apply_discount(2000, 25) == 1500
assert cart_total([(250, 4)]) == 1000
assert cart_total([(250, 1), (1000, 1)]) == 1250
assert cart_total([]) == 0
assert apply_discount(2000, 0) == 2000
assert apply_discount(2000, 100) == 0
with pytest.raises(ValueError):
    apply_discount(2000, 150)
with pytest.raises(ValueError):
    apply_discount(2000, -10)
assert shipping(2000) == 499
assert shipping(8000) == 0
assert shipping(5000) == 0
'''


def test_asserts_outside_tests_catch_no_planted_bug(learner):
    """A planted bug that only stops the file loading is not a catch (pytest says "1 passed")."""
    start(learner, SLUG)
    ref.write_tests(learner, "tax", extra=TOP_LEVEL)
    ref.fix_shop(learner)
    r = check(learner)
    assert r.returncode == 1
    assert "✓ Task 1" in r.stdout, r.stdout
    for task in (2, 3, 4, 5):
        assert f"✓ Task {task}" not in r.stdout, r.stdout
    assert "Your file has code outside test functions (lines " in r.stdout, r.stdout
    assert "move each assert into a `def test_...():` function" in r.stdout


def test_tax_assert_outside_a_test_does_not_pass_task_1(learner):
    start(learner, SLUG)
    ref.write_tests(learner, "discount", extra="\nassert price_with_tax(1000) == 1200\n")
    r = check(learner)
    assert r.returncode == 1
    assert "✓ Task 1" not in r.stdout, r.stdout
    assert "Your file has code outside test functions (line " in r.stdout, r.stdout


def test_shipping_assert_outside_a_test_does_not_reveal_the_bug(learner):
    start(learner, SLUG)
    ref.write_tests(learner, *[n for n in REQUIRED if n != "shipping"],
                    extra="\nassert shipping(5000) == 0\n")
    ref.fix_shop(learner)
    r = check(learner)
    assert r.returncode == 1
    for task in (1, 2, 3, 4):
        assert f"✓ Task {task}" in r.stdout, r.stdout
    assert "✓ Task 5" not in r.stdout
    assert "code outside test functions" in r.stdout and "On the shop.py you were given" in r.stdout


def run_junit(tmp_path, test_file):
    """Run pytest on one file and read its report the way the checks do."""
    (tmp_path / "pytest.ini").write_text("[pytest]\n")
    (tmp_path / "test_shop.py").write_text(test_file)
    code = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider",
                           "--junitxml", "report.xml", "-o", "junit_family=xunit2", "test_shop.py"],
                          cwd=tmp_path, capture_output=True, text=True).returncode
    c = checks_module()
    return c.Run(code, c.read_report(tmp_path / "report.xml"))


@pytest.mark.parametrize("test_file", [
    "def test_ok():\n    assert 1 + 1 == 3\n",
    "class TestShop:\n    def test_ok(self):\n        assert 1 + 1 == 3\n",
    "import pytest\n\n@pytest.fixture\ndef cart():\n    raise ValueError('bad')\n\n"
    "def test_ok(cart):\n    pass\n",
], ids=["function", "class_method", "fixture_error"])
def test_a_real_test_going_red_is_a_catch(tmp_path, test_file):
    run = run_junit(tmp_path, test_file)
    assert run.caught and not run.load_failed


def test_a_file_that_fails_to_load_is_not_a_catch(tmp_path):
    run = run_junit(tmp_path, "def test_ok():\n    pass\n\nassert 1 + 1 == 3\n")
    assert run.code == 2 and run.load_failed and not run.caught


def test_checks_outside_tests_are_found():
    c = checks_module()
    tree = ast.parse("import pytest\nassert 1 == 1\n\ndef test_a():\n    assert True\n\n"
                     "with pytest.raises(ValueError):\n    int('x')\n")
    assert c.checks_outside_tests(tree) == [2, 7]


# ---------------------------------------------------------------- tests pytest skips by name


def test_name_without_test_prefix_is_named(learner):
    start(learner, SLUG)
    renamed = TESTS["shipping"].replace("def test_order_of_exactly_5000_ships_free",
                                        "def shipping_works")
    ref.write_tests(learner, *[n for n in REQUIRED if n != "shipping"], extra=renamed)
    ref.fix_shop(learner)
    r = check(learner)
    assert r.returncode == 1
    assert "pytest skips shipping_works" in r.stdout, r.stdout
    assert "Rename shipping_works to test_shipping_works" in r.stdout
    assert "don't reveal its bug yet" in r.stdout


def test_name_without_test_prefix_is_named_in_a_slipped_message(learner):
    start(learner, SLUG)
    ref.write_tests(learner, "discount",
                    extra="\ndef price_with_tax_works():\n    assert price_with_tax(1000) == 1200\n")
    r = check(learner)
    assert "Rename price_with_tax_works to test_price_with_tax_works" in r.stdout, r.stdout
    assert "adds no tax at all" in r.stdout


def test_helpers_and_fixtures_are_not_called_skipped_tests():
    c = checks_module()
    tree = ast.parse('''
import pytest

def check_tax(price, expected):
    assert price_with_tax(price) == expected

def check_cart():
    assert cart_total([]) == 0

@pytest.fixture
def cart():
    assert True
    return []

def test_tax(cart):
    check_tax(1000, 1200)
    check_cart()

def shipping_works():
    assert shipping(5000) == 0

@pytest.mark.parametrize("price, expected", [(1000, 1200)])
def tax_cases(price, expected):
    assert price_with_tax(price) == expected

def Test_refused():
    with pytest.raises(ValueError):
        apply_discount(2000, 150)

def not_a_test():
    return 1
''')
    assert c.unprefixed_tests(tree) == ["shipping_works", "tax_cases", "Test_refused"]
    assert c.prefixed_name("Test_refused") == "test_refused"
    assert c.prefixed_name("shipping_works") == "test_shipping_works"


# ---------------------------------------------------------------- two tests with one name


def test_two_tests_with_one_name_are_named(learner):
    start(learner, SLUG)
    copy = '''
def test_cart_total_multiplies_by_quantity():
    assert cart_total([(250, 1), (1000, 1)]) == 1250
'''
    ref.write_tests(learner, "tax", "discount", "quantity", extra=copy)
    r = check(learner)
    assert r.returncode == 1
    assert re.search(r"has two functions called test_cart_total_multiplies_by_quantity "
                     r"\(lines \d+ and \d+\)", r.stdout), r.stdout
    assert "Python keeps only the last one" in r.stdout


def test_duplicate_methods_in_a_test_class_are_found():
    c = checks_module()
    tree = ast.parse("class TestShop:\n    def test_a(self):\n        pass\n\n"
                     "    def test_a(self):\n        pass\n")
    assert c.duplicate_def(tree) == ("test_a", 2, 5)
    assert c.duplicate_def(ast.parse("def test_a():\n    pass\n")) is None


def test_a_stray_assert_outside_a_test_only_reds_the_task_it_breaks(learner):
    """Every other version is still judged on its own after one fails to load."""
    start(learner, SLUG)
    ref.write_tests(learner, *REQUIRED, extra="\nassert price_with_tax(1000) == 1200\n")
    ref.fix_shop(learner)
    r = check(learner)
    assert r.returncode == 1
    assert "✓ Task 1" not in r.stdout, r.stdout
    assert "code outside test functions (line " in r.stdout
    for task in (2, 3, 4, 5):
        assert f"✓ Task {task}" in r.stdout, r.stdout


CART_FIXTURE = """
@pytest.fixture
def cart():
    return [(250, 4), (1000, 1)]
"""

CART_TESTS = """

def test_cart_total_of_the_fixture_cart(cart):
    assert cart_total(cart) == 2000


def test_a_test_can_change_its_cart(cart):
    cart.append((500, 2))
    assert cart_total(cart) == 3000
"""


def test_tests_that_use_a_fixture_in_the_test_file_pass(learner):
    start(learner, SLUG)
    ref.write_tests(learner, *ref.TESTS, extra=CART_FIXTURE + CART_TESTS)
    ref.fix_shop(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout


def test_tests_that_use_a_fixture_from_conftest_pass(learner):
    """A fixture in conftest.py next to test_shop.py reaches the copies the checks run."""
    start(learner, SLUG)
    ref.write_tests(learner, *ref.TESTS, extra=CART_TESTS)
    (learner / ref.WORK / "conftest.py").write_text("import pytest\n\n" + CART_FIXTURE)
    ref.fix_shop(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
