"""Split it into dev and held-out"""

import copy

from _checks import ONCE, SPLIT, TASK2, read_test_set, ref_split, run, solution

from course.testing import expect, fail


def ids(cases):
    return [case["id"] for case in cases]


def check_split(s, cases, **kwargs):
    original = copy.deepcopy(cases)
    got = run(s, "split", cases, task="Task 2", see=TASK2, **kwargs)
    shown = ", ".join(f"{k}={v}" for k, v in kwargs.items())
    call = f"split(cases{', ' + shown if shown else ''})"
    if not (isinstance(got, (tuple, list)) and len(got) == 2
            and all(isinstance(x, list) for x in got)):
        what = (f"a {type(got).__name__} of {len(got)} items" if isinstance(got, (tuple, list))
                else type(got).__name__)
        fail(f"{call} should give back two values, the dev list and the held-out list, so that "
             f"`dev, held_out = {call}` works, but it gave back {what}: {got!r:.120}. End with "
             "`return shuffled[:cut], shuffled[cut:]`.", see=SPLIT)
    dev, held_out = got
    expect(cases == original,
           f"{call} changed the list it was given: its order is now {', '.join(ids(cases)[:6])}... "
           "Shuffle a copy, `shuffled = list(cases)`, so the caller's list stays as it was.",
           see=SPLIT)
    want_dev, want_held = ref_split(original, **kwargs)
    expect(sorted(ids(dev) + ids(held_out)) == sorted(ids(original)),
           f"{call}: the dev set and the held-out set together should hold every case exactly "
           f"once, but they hold {len(dev)} + {len(held_out)} cases for {len(original)}.", see=SPLIT)
    expect(len(dev) == len(want_dev),
           f"{call} put {len(dev)} cases in the dev set, but it should put {len(want_dev)}: "
           f"{kwargs.get('dev_share', 0.5)} of {len(original)}. Cut at "
           "`round(len(shuffled) * dev_share)`, and use the parameter dev_share, not a number.",
           see=SPLIT)
    if ids(dev) == ids(original)[:len(dev)]:
        fail(f"{call}'s dev set is the first {len(dev)} cases of the file, in order. Shuffle first: "
             "a file is often in the order the questions were written, so its first half and its "
             "second half can be different kinds of question.", see=SPLIT)
    if ids(dev) != ids(want_dev):
        fail(f"{call}'s dev set starts {', '.join(ids(dev)[:5])}, but with the seed it should "
             f"start {', '.join(ids(want_dev)[:5])}. Shuffle with your own random generator made "
             "from the seed parameter: `random.Random(seed).shuffle(shuffled)`. (Plain "
             "random.shuffle() gives a new order every run, so your dev set would change.)",
             see=ONCE)
    expect(ids(held_out) == ids(want_held),
           f"{call}'s held-out set should be the rest of the shuffled cases, in their shuffled "
           f"order: {', '.join(ids(want_held)[:5])}...", see=SPLIT)


def test_split_the_test_set():
    """split() gives a dev set of 15 and a held-out set of 15, the same every time"""
    s = solution()
    check_split(s, read_test_set())


def test_split_uses_its_parameters():
    """split() uses its seed and dev_share parameters"""
    s = solution()
    cases = read_test_set()
    check_split(s, cases, seed=7)
    check_split(s, cases, dev_share=0.4)
