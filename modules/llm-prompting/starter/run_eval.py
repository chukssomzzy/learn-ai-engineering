"""Ready-made: score TEMPLATE, your best prompt, on the 20 eval tickets, and print the result.

From the course folder:
    uv run python work/llm-prompting/run_eval.py     (the fake model, from this module's .env)
    uv run course live llm-prompting                 (a real model, recorded: Task 5)
"""

import time

from solution import TEMPLATE, load_eval_set, score

items = load_eval_set()
started = time.monotonic()
accuracy, misses = score(TEMPLATE, items)
seconds = time.monotonic() - started
print(f"accuracy: {accuracy:.0%} ({len(items) - len(misses)} of {len(items)} right, "
      f"in {seconds:.0f} seconds)")
for miss in misses:
    print(f"- expected {miss['expected']}, got {miss['got']!r}: {miss['ticket']}")
