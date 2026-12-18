"""The regression gate: score the bot on the dev set, compare with the committed baseline, and
fail (exit code 1) if a score dropped by more than THRESHOLD.

    uv run python work/llm-judges/gate.py           # compare with baseline.json
    uv run python work/llm-judges/gate.py --save    # write the current scores to baseline.json

Your GitHub workflow runs it on every push, against the course's fake model (Task 4).
"""

import json
import sys
from pathlib import Path

import bot  # the Q&A bot, ready-made
from judges import DEV, chunks_of, judge  # your judge, from Task 1

HERE = Path(__file__).parent  # work/llm-judges/
BASELINE = HERE / "baseline.json"
THRESHOLD = 0.05  # how far a score may drop before the gate fails


# ---------------------------------------------------------------------------------------------
# Your code. Replace each `raise NotImplementedError` with your own.


def scores(cases):
    """Task 4: answer each case with the bot (bot.answer, from the case's chunks) and grade the
    answers. Give back {"good": the share the judge calls "good", "cites": the share of the
    cases with a lesson whose answer cites a chunk of that lesson}."""
    raise NotImplementedError


def regressions(now, before, threshold=THRESHOLD):
    """Task 4: the sorted names of the scores in before that dropped by more than threshold in
    now. A score missing from now counts as 0."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Ready-made: the gate itself


def main(args):
    path = Path(args[args.index("--baseline") + 1]) if "--baseline" in args else BASELINE
    now = scores(DEV)
    if "--save" in args:
        path.write_text(json.dumps(now, indent=2) + "\n")
        print(f"Saved the scores on the {len(DEV)} dev questions to {path.name}:")
        for name, value in now.items():
            print(f"  {name:<8}{value:.2f}")
        print("Commit it: it's the baseline the gate compares with.")
        return 0
    if not path.is_file():
        print(f"There's no {path.name} yet. Make it with --save, then commit it (Task 4).")
        return 1
    before = json.loads(path.read_text())
    dropped = regressions(now, before)
    print(f"Regression gate: {len(DEV)} dev questions, a score may drop by {THRESHOLD:.2f}")
    print(f"  {'score':<8}{'baseline':>10}{'now':>8}")
    for name in before:
        mark = "  ✗ dropped" if name in dropped else ""
        print(f"  {name:<8}{before[name]:>10.2f}{now.get(name, 0):>8.2f}{mark}")
    if dropped:
        print(f"FAILED: {', '.join(dropped)} dropped by more than {THRESHOLD:.2f}.")
        return 1
    print("Passed: no score dropped.")
    return 0


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    sys.exit(main(sys.argv[1:]))
