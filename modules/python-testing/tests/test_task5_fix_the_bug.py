"""Find and fix the real bug"""

from _checks import (PROJECT, RED_GREEN, correct_source, explain_wrong_test, healthy, not_caught,
                     out_of_time, run_on)

from course.testing import call, expect, fail, get_function, load_solution

# Calls that show whether each function in shop.py follows the spec.
SAMPLES = {
    "shipping": [(0,), (2000,), (4999,), (5000,), (5001,), (12000,)],
    "price_with_tax": [(1000,), (999,), (250,), (0,)],
    "apply_discount": [(2000, 25), (2000, 0), (2000, 100), (995, 10)],  # 895.5: rounded down
    "cart_total": [([],), ([(250, 4), (1000, 1)],)],
}


def reference():
    namespace = {}
    exec(correct_source(), namespace)  # noqa: S102 - the course's own reference code
    return namespace


def shown(args):
    return ", ".join(repr(a) for a in args)


def revealed():
    """Task 5 starts with red: the learner's tests must fail on the shop.py they were given.

    The other two checks start here too, so they don't give the bug away before a test finds it.
    """
    healthy()
    given = run_on("given")
    out_of_time(given)
    if given.caught:
        return
    not_caught(
        given, "the shop.py you were given",
        "All your tests pass on the shop.py you were given, so they don't reveal its bug yet. "
        "Write the shipping() tests from Task 5, one behaviour per test: an order under 5000, an "
        "order over 5000, and an order of exactly 5000. Work out each expected value from the "
        "spec, not from what shipping() gives back.",
        "lesson.md#task-5-find-and-fix-the-real-bug",
    )


def test_your_tests_reveal_the_bug():
    """Your tests reveal the bug in the shop.py you were given"""
    revealed()


def test_shipping_follows_the_spec():
    """shipping() in your shop.py follows the spec"""
    revealed()
    shop = load_solution("shop.py")
    ref = reference()
    for name in ["shipping", "price_with_tax", "apply_discount", "cart_total"]:
        func = get_function(shop, name)
        for args in SAMPLES[name]:
            got, want = call(func, *args), ref[name](*args)
            if got == want:
                continue
            if name == "shipping":
                fail(f"shipping({shown(args)}) in your shop.py gives back {got!r}, but the spec says "
                     f"{want!r}: orders of 5000 or more ship free, smaller ones pay 499. Fix the "
                     "comparison in shipping(), then run your tests again.", see=RED_GREEN)
            fail(f"{name}({shown(args)}) in your shop.py gives back {got!r}, but it should give "
                 f"{want!r}. The only bug is in shipping(): put {name}() back the way it was.",
                 see=PROJECT)


def test_your_tests_pass_on_your_shop():
    """Your tests pass on your fixed shop.py"""
    revealed()
    run = run_on("yours")
    if run.code is None:
        fail("Your tests took too long on your own shop.py and were stopped. If the computer is "
             "busy, check again. Otherwise, is there a loop in shop.py that never ends?",
             see=RED_GREEN)
    wrong = [c for c in run.cases if c.outcome in ("failed", "error")]
    detail = "\n".join("  " + explain_wrong_test(c)[0] for c in wrong[:3])
    expect(run.green,
           f"Your tests fail on your own shop.py, work/python-testing/shop.py:\n{detail}\n"
           "Fix shop.py until `uv run pytest work/python-testing` shows every test passing "
           "(green). Change shop.py, not the test: the test follows the spec.",
           see=RED_GREEN)
