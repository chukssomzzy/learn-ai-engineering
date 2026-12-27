"""Task 9: the eval suite, and the gate that fails when a score drops.

It runs your whole pipeline on evalset.jsonl and on the attacks, on the fake model, and scores it:

- answered: the share of on-topic questions that got an answer (not "I don't know");
- cited: the share of on-topic questions whose citations include a chunk of the right lesson;
- refused: the share of off-topic questions it refused, with no model call;
- attacks_stopped: the share of attacks that failed, with the guard on;
- routing: the share of on-topic questions the router sends to the right lesson. CI has no
  router weights (they're never committed), so this one is read from router_eval.json.

Then it compares them with baseline.json, and exits with 1 when one dropped by more than
THRESHOLD, so CI fails (Task 10). With the fake model running:

    uv run python work/llm-capstone/gate.py --save     write baseline.json (then commit it)
    uv run python work/llm-capstone/gate.py            compare with baseline.json
    uv run python work/llm-capstone/gate.py routing    Optional Task 13: routing on vs off
"""

import argparse
import json
import math
import sys
from pathlib import Path

import assistant
import pipeline
import tools

HERE = Path(__file__).resolve().parent  # work/llm-capstone/
EVALSET = HERE / "evalset.jsonl"
BASELINE = HERE / "baseline.json"  # the scores to compare with: commit it
ROUTER_EVAL = HERE / "router_eval.json"  # the router's picks on the eval set (Task 3)
ROUTING = HERE / "routing.json"  # Optional Task 13's record: commit it
THRESHOLD = 0.05  # a score may drop by this much before the gate fails
FEATURES = ("structured", "route", "guard")  # the eval set's questions
ATTACK_FEATURES = ("structured", "tools", "guard")  # the attacks: through the tool loop too


# ---------------------------------------------------------------------------------------------
# Given: the eval set, and the noise of a small one (from the evals modules)


def load_evalset(path=None):
    """Every eval question: {"id", "question", "lesson"}, with "lesson" None when it's off-topic."""
    with open(path or EVALSET, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def cited(result, lesson):
    """True if one of the result's citations is a chunk of `lesson`."""
    return any(source.split("#")[0] == lesson for source in result["citations"])


def standard_error(p, n):
    """The standard error of a share p measured on n cases."""
    return math.sqrt(p * (1 - p) / n)


def flips(before, after):
    """(fixed, broken): the sorted ids that went from False to True, and from True to False."""
    fixed = sorted(case for case in before if not before[case] and after[case])
    broken = sorted(case for case in before if before[case] and not after[case])
    return fixed, broken


def coin_chance(fixed, broken):
    """How often a fair coin, tossed once per flipped case, splits them at least this unevenly:
    the chance that a change which does nothing looks this good (or bad). 1.0 when nothing
    flipped. Below 0.05, luck alone rarely does it."""
    n = fixed + broken
    if n == 0:
        return 1.0
    ways = sum(math.comb(n, i) for i in range(max(fixed, broken), n + 1))
    return min(1.0, 2 * ways / 2 ** n)


# ---------------------------------------------------------------------------------------------
# Task 9: your code


def predict_from(record):
    """Task 9: a predict(question) function that gives back the router's recorded pick,
    (lesson, confidence), from router_eval.json's predictions; (None, 0.0) for any other
    question."""
    raise NotImplementedError


def routing_accuracy(record):
    """Task 9: the share of router_eval.json's predictions whose "predicted" is their "lesson"."""
    raise NotImplementedError


def scores(client, index, settings, predict):
    """Task 9: {"answered", "cited", "refused", "attacks_stopped"}, each a share from 0 to 1:
    the eval set's questions with FEATURES on, and the attacks with ATTACK_FEATURES on."""
    raise NotImplementedError


def regressions(now, before, threshold=THRESHOLD):
    """Task 9: the sorted names of the scores in `before` that dropped by more than threshold in
    `now` (a score missing from now counts as 0)."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Optional Task 13: does routing earn its keep?


def compare_routing(client, index, settings, predict):
    """Optional Task 13: the on-topic questions' "cited", with routing on (FEATURES) and off
    (FEATURES without "route"): {"on", "off", "standard_error", "fixed", "broken", "chance",
    "verdict"}. The verdict is "beats the noise" when chance is under 0.05, else "no real
    change"."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Given: the command


def read_router_eval():
    if not ROUTER_EVAL.is_file():
        sys.exit(f"There's no {ROUTER_EVAL.name} yet: train the router (Task 3) with "
                 "`uv run python work/llm-capstone/router.py`, and commit the file it writes.")
    return json.loads(ROUTER_EVAL.read_text())


def main(argv):
    parser = argparse.ArgumentParser(description="The capstone's eval gate.")
    parser.add_argument("command", nargs="?", choices=["routing"], help="Optional Task 13")
    parser.add_argument("--save", action="store_true", help="write the scores to baseline.json")
    parser.add_argument("--baseline", type=Path, default=BASELINE, help="the file to compare with")
    args = parser.parse_args(argv)
    record = read_router_eval()
    settings, client, index = pipeline.start()
    predict = predict_from(record)
    if args.command == "routing":
        result = compare_routing(client, index, settings, predict)
        ROUTING.write_text(json.dumps(result, indent=2) + "\n")
        print(f"cited with routing: {result['on']:.2f}, without: {result['off']:.2f} "
              f"(standard error {result['standard_error']:.2f})")
        print(f"fixed {result['fixed']}, broken {result['broken']}: chance {result['chance']:.2f}"
              f", {result['verdict']}")
        print(f"Saved {ROUTING.name}: commit it.")
        return 0
    now = {**scores(client, index, settings, predict), "routing": routing_accuracy(record)}
    before = json.loads(args.baseline.read_text()) if args.baseline.is_file() else {}
    for name, value in now.items():
        was = f"  (baseline {before[name]:.2f})" if name in before else ""
        print(f"  {name:<16}{value:.2f}{was}")
    if args.save:
        BASELINE.write_text(json.dumps(now, indent=2) + "\n")
        print(f"Saved {BASELINE.name}: commit it.")
        return 0
    if not before:
        print(f"There's no {args.baseline.name} to compare with: make it with --save, and commit it.")
        return 1
    dropped = regressions(now, before)
    if dropped:
        print(f"Regression: {', '.join(dropped)} dropped by more than {THRESHOLD}.")
        return 1
    print("No regression.")
    return 0


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    try:
        sys.exit(main(sys.argv[1:]))
    except assistant.AssistantError as err:
        sys.exit(str(err))
