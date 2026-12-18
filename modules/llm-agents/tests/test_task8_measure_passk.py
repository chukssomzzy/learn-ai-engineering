"""Measure pass^k"""

import math

from _checks import EVALS_FILE, EVERY_RUN, TASK8, evals, run

from course.testing import expect, fail

OPTIONAL = True

# Two tasks, 3 runs each: t01 passes all 3, t02 passes 1 of 3.
RECORDS = ([{"id": "t01", "run": n, "passed": True} for n in (1, 2, 3)]
           + [{"id": "t02", "run": n, "passed": n == 2} for n in (1, 2, 3)])


def close(a, b):
    return isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) < 1e-9


def test_pass_hat_k():
    """pass_hat_k() averages C(c, k) / C(n, k) over the tasks"""
    e = evals()
    want = {1: (1 + 1 / 3) / 2, 2: 0.5, 3: 0.5}
    for k, value in want.items():
        got = run(e, "pass_hat_k", RECORDS, k, task="Task 8", see=TASK8, file=EVALS_FILE)
        if k == 2 and close(got, (1 + (1 / 3) ** 2) / 2):
            fail("pass_hat_k(records, 2) gave (c / n) ** k averaged over the tasks. That guesses "
                 "each run's chance from the runs you have, then multiplies: it overestimates. "
                 "Count the ways instead: math.comb(c, k) / math.comb(n, k), which is 0 for a task "
                 "that passed only once.", see=EVERY_RUN)
        if k == 2 and close(got, want[1]):
            fail("pass_hat_k(records, 2) gave the same as pass_hat_k(records, 1): use k.",
                 see=EVERY_RUN)
        expect(close(got, value),
               f"pass_hat_k(records, {k}) gave {got!r}, but for one task passing 3 of 3 runs and "
               f"one passing 1 of 3 it should be {value:.4f}: for each task, "
               f"math.comb(c, k) / math.comb(n, k), then the average over the tasks.", see=EVERY_RUN)


def test_pass_at_k():
    """pass_at_k() averages 1 - C(n - c, k) / C(n, k) over the tasks"""
    e = evals()
    want = {1: (1 + 1 / 3) / 2, 2: (1 + 1 - math.comb(2, 2) / math.comb(3, 2)) / 2, 3: 1.0}
    for k, value in want.items():
        got = run(e, "pass_at_k", RECORDS, k, task="Task 8", see=TASK8, file=EVALS_FILE)
        expect(close(got, value),
               f"pass_at_k(records, {k}) gave {got!r}, but it should be {value:.4f}: for each task, "
               "1 - math.comb(n - c, k) / math.comb(n, k) (the chance that NOT all k runs fail), "
               "then the average over the tasks.", see=EVERY_RUN)


def test_one_task_counts_once():
    """each task counts once, however its runs are ordered"""
    e = evals()
    mixed = [RECORDS[i] for i in (3, 0, 4, 1, 5, 2)]
    got = run(e, "pass_hat_k", mixed, 3, task="Task 8", see=TASK8, file=EVALS_FILE)
    expect(close(got, 0.5),
           f"pass_hat_k() of the same runs in another order gave {got!r}, not 0.5. Group the "
           "records by their \"id\", not by their position in the list.", see=EVERY_RUN)
